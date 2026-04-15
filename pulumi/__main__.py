"""
Azure SaaS Platform — Pulumi Entry Point
=========================================
Provisions the core application platform for a multi-tenant UK SaaS product:
  - Resource Group (with mandatory tagging)
  - AKS cluster (via ComponentResource)
  - Azure SQL database (via ComponentResource)
  - Storage Account (blob + queue for async processing)
  - Key Vault (secrets management, RBAC-enabled)
  - App Service Plan + App Service (customer-facing API)

All resources follow the naming convention:
  {resource_prefix}-{project}-{environment}-{suffix}
"""

import pulumi
from pulumi import Config, Output, ResourceOptions
import pulumi_azure_native as azure_native
from pulumi_azure_native import resources, storage, keyvault, web

from components.aks_cluster import AksCluster, AksClusterArgs
from components.database import AzureSqlDatabase, AzureSqlDatabaseArgs


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
config = Config()
environment = config.require("environment")
project_name = config.require("project_name")
cost_centre = config.require("cost_centre")

aks_node_count = config.require_int("aks_node_count")
aks_node_vm_size = config.require("aks_node_vm_size")
aks_kubernetes_version = config.require("aks_kubernetes_version")

sql_sku = config.require("sql_sku")
sql_max_size_gb = config.require_int("sql_max_size_gb")

app_service_sku_name = config.require("app_service_sku_name")

storage_replication = config.require("storage_replication")
storage_tier = config.require("storage_tier")

azure_config = Config("azure-native")
location = azure_config.require("location")

# Standard tags applied to every resource — enforced by Sentinel policy
common_tags = {
    "environment": environment,
    "project": project_name,
    "cost-centre": cost_centre,
    "managed-by": "pulumi",
    "owner": "platform-engineering",
}

# Naming helper — keeps names consistent across the stack
def name(resource_type: str, suffix: str = "") -> str:
    base = f"{resource_type}-{project_name}-{environment}"
    return f"{base}-{suffix}" if suffix else base


# ---------------------------------------------------------------------------
# Resource Group
# ---------------------------------------------------------------------------
resource_group = resources.ResourceGroup(
    name("rg"),
    resource_group_name=name("rg"),
    location=location,
    tags=common_tags,
)

# ---------------------------------------------------------------------------
# AKS Cluster (ComponentResource)
# ---------------------------------------------------------------------------
aks = AksCluster(
    name("aks"),
    args=AksClusterArgs(
        resource_group_name=resource_group.name,
        location=resource_group.location,
        node_count=aks_node_count,
        node_vm_size=aks_node_vm_size,
        kubernetes_version=aks_kubernetes_version,
        tags=common_tags,
    ),
    opts=ResourceOptions(parent=resource_group),
)

# ---------------------------------------------------------------------------
# Azure SQL Database (ComponentResource)
# ---------------------------------------------------------------------------
sql = AzureSqlDatabase(
    name("sql"),
    args=AzureSqlDatabaseArgs(
        resource_group_name=resource_group.name,
        location=resource_group.location,
        sku_name=sql_sku,
        max_size_gb=sql_max_size_gb,
        administrator_login="sqladmin",
        tags=common_tags,
    ),
    opts=ResourceOptions(parent=resource_group),
)

# ---------------------------------------------------------------------------
# Storage Account — blob containers for SaaS tenant data, queues for async
# ---------------------------------------------------------------------------
# Storage account names must be 3-24 lowercase alphanumeric characters
storage_account_name = f"st{project_name.replace('-', '')}{environment}"[:24]

storage_account = storage.StorageAccount(
    name("st"),
    account_name=storage_account_name,
    resource_group_name=resource_group.name,
    location=resource_group.location,
    sku=storage.SkuArgs(
        name=f"{storage_tier}_{storage_replication}",
    ),
    kind=storage.Kind.STORAGE_V2,
    enable_https_traffic_only=True,
    minimum_tls_version=storage.MinimumTlsVersion.TLS1_2,
    allow_blob_public_access=False,
    tags=common_tags,
)

# Blob container for tenant file uploads
tenant_blob_container = storage.BlobContainer(
    name("blob", "tenant-uploads"),
    container_name="tenant-uploads",
    account_name=storage_account.name,
    resource_group_name=resource_group.name,
    public_access=storage.PublicAccess.NONE,
)

# ---------------------------------------------------------------------------
# Key Vault — centralised secrets for the SaaS platform
# ---------------------------------------------------------------------------
current_client = azure_native.authorization.get_client_config()

key_vault = keyvault.Vault(
    name("kv"),
    vault_name=f"kv-{project_name}-{environment}"[:24],
    resource_group_name=resource_group.name,
    location=resource_group.location,
    properties=keyvault.VaultPropertiesArgs(
        tenant_id=current_client.tenant_id,
        sku=keyvault.SkuArgs(
            family=keyvault.SkuFamily.A,
            name=keyvault.SkuName.STANDARD,
        ),
        enable_rbac_authorization=True,
        enabled_for_deployment=False,
        enabled_for_disk_encryption=False,
        enabled_for_template_deployment=False,
        soft_delete_retention_in_days=90,
        enable_soft_delete=True,
    ),
    tags=common_tags,
)

# ---------------------------------------------------------------------------
# App Service Plan + App Service — customer-facing SaaS API
# ---------------------------------------------------------------------------
app_service_plan = web.AppServicePlan(
    name("asp"),
    name=name("asp"),
    resource_group_name=resource_group.name,
    location=resource_group.location,
    kind="Linux",
    reserved=True,
    sku=web.SkuDescriptionArgs(
        name=app_service_sku_name,
        tier="PremiumV3" if app_service_sku_name.startswith("P") else "Basic",
    ),
    tags=common_tags,
)

app_service = web.WebApp(
    name("app", "api"),
    name=name("app", "api"),
    resource_group_name=resource_group.name,
    location=resource_group.location,
    server_farm_id=app_service_plan.id,
    https_only=True,
    site_config=web.SiteConfigArgs(
        linux_fx_version="PYTHON|3.11",
        always_on=True if app_service_sku_name.startswith("P") else False,
        min_tls_version=web.SupportedTlsVersions.ONE_POINT_TWO,
        ftps_state=web.FtpsState.DISABLED,
        http20_enabled=True,
        app_settings=[
            web.NameValuePairArgs(name="AZURE_KEY_VAULT_URI", value=key_vault.properties.vault_uri),
            web.NameValuePairArgs(name="AZURE_STORAGE_ACCOUNT", value=storage_account.name),
            web.NameValuePairArgs(name="ENVIRONMENT", value=environment),
        ],
    ),
    identity=web.ManagedServiceIdentityArgs(
        type=web.ManagedServiceIdentityType.SYSTEM_ASSIGNED,
    ),
    tags=common_tags,
)

# ---------------------------------------------------------------------------
# Stack Exports
# ---------------------------------------------------------------------------
pulumi.export("resource_group_name", resource_group.name)
pulumi.export("resource_group_id", resource_group.id)

pulumi.export("aks_cluster_name", aks.cluster_name)
pulumi.export("aks_cluster_id", aks.cluster_id)
pulumi.export("aks_kube_config", aks.kube_config)

pulumi.export("sql_server_fqdn", sql.server_fqdn)
pulumi.export("sql_database_name", sql.database_name)
pulumi.export("sql_connection_string", sql.connection_string)

pulumi.export("storage_account_name", storage_account.name)
pulumi.export("storage_account_id", storage_account.id)
pulumi.export("storage_primary_endpoints", storage_account.primary_endpoints)

pulumi.export("key_vault_name", key_vault.name)
pulumi.export("key_vault_uri", key_vault.properties.vault_uri)
pulumi.export("key_vault_id", key_vault.id)

pulumi.export("app_service_name", app_service.name)
pulumi.export("app_service_default_hostname", app_service.default_host_name)
pulumi.export("app_service_outbound_ips", app_service.outbound_ip_addresses)

pulumi.export("environment", environment)
pulumi.export("location", location)

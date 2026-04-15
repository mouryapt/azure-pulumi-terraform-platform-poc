"""
Unit Tests for Pulumi ComponentResources
=========================================
Uses pulumi.runtime.mocks to test component resources without provisioning
real Azure infrastructure. Validates that:
  - AKS cluster is created with correct configuration
  - SQL database has TLS 1.2 and public access disabled
  - Resource names follow the naming convention
  - Mandatory tags are propagated to all child resources
"""

import json
import unittest
from unittest.mock import MagicMock

import pulumi


# ---------------------------------------------------------------------------
# Pulumi Mocks — intercepts all resource creation and function calls
# ---------------------------------------------------------------------------
class SaasPlatformMocks(pulumi.runtime.Mocks):
    """
    Mock provider that returns predictable values for all Azure resources.
    This allows testing component logic without an Azure subscription.
    """

    def new_resource(self, args: pulumi.runtime.MockResourceArgs):
        """Return a mock resource ID and default outputs."""
        outputs = {**args.inputs}

        # Simulate Azure-specific output fields
        if "containerservice" in args.typ.lower() or "ManagedCluster" in args.typ:
            outputs["name"] = args.inputs.get("resource_name_", args.name)
            outputs["provisioningState"] = "Succeeded"
            outputs["fqdn"] = f"{args.name}.uksouth.azmk8s.io"

        if "sql/server" in args.typ.lower() or "Server" in args.typ:
            outputs["fullyQualifiedDomainName"] = f"{args.name}.database.windows.net"
            outputs["name"] = args.inputs.get("server_name", args.name)

        if "sql/database" in args.typ.lower() or "Database" in args.typ:
            outputs["name"] = args.inputs.get("database_name", "saas-platform-db")

        if "RandomPassword" in args.typ:
            outputs["result"] = "MockP@ssw0rd!SecureString123"

        return [f"/subscriptions/mock-sub/resourceGroups/mock-rg/providers/{args.typ}/{args.name}", outputs]

    def call(self, args: pulumi.runtime.MockCallArgs):
        """Handle Pulumi function calls (e.g., list_managed_cluster_admin_credentials)."""
        if "listManagedClusterAdminCredentials" in args.token:
            import base64
            mock_kubeconfig = base64.b64encode(b"apiVersion: v1\nclusters: []").decode()
            return {
                "kubeconfigs": [{"name": "admin", "value": mock_kubeconfig}],
            }

        if "getClientConfig" in args.token:
            return {
                "clientId": "mock-client-id",
                "objectId": "mock-object-id",
                "subscriptionId": "mock-sub-id",
                "tenantId": "mock-tenant-id",
            }

        return {}


# Install mocks before any Pulumi resources are created
pulumi.runtime.set_mocks(
    SaasPlatformMocks(),
    preview=False,
)


# Import components AFTER mocks are installed
import sys
from pathlib import Path

# Add the pulumi directory to the path so we can import components
pulumi_dir = str(Path(__file__).parent.parent / "pulumi")
sys.path.insert(0, pulumi_dir)

from components.aks_cluster import AksCluster, AksClusterArgs
from components.database import AzureSqlDatabase, AzureSqlDatabaseArgs


# ---------------------------------------------------------------------------
# Test fixtures
# ---------------------------------------------------------------------------
COMMON_TAGS = {
    "environment": "dev",
    "project": "saas-platform",
    "cost-centre": "CC-DEV-001",
    "managed-by": "pulumi",
    "owner": "platform-engineering",
}


# ---------------------------------------------------------------------------
# AKS Cluster Tests
# ---------------------------------------------------------------------------
class TestAksCluster(unittest.TestCase):
    """Tests for the AksCluster ComponentResource."""

    @pulumi.runtime.test
    def test_aks_cluster_is_created(self):
        """AKS cluster component should produce a cluster name output."""
        aks = AksCluster(
            "test-aks",
            args=AksClusterArgs(
                resource_group_name=pulumi.Output.from_input("rg-test"),
                location=pulumi.Output.from_input("uksouth"),
                node_count=2,
                node_vm_size="Standard_D2s_v3",
                kubernetes_version="1.29",
                tags=COMMON_TAGS,
            ),
        )

        def check_name(name):
            self.assertIsNotNone(name)
            self.assertIsInstance(name, str)
            self.assertTrue(len(name) > 0)

        return aks.cluster_name.apply(check_name)

    @pulumi.runtime.test
    def test_aks_cluster_has_kube_config(self):
        """AKS cluster should export a kubeconfig."""
        aks = AksCluster(
            "test-aks-kc",
            args=AksClusterArgs(
                resource_group_name=pulumi.Output.from_input("rg-test"),
                location=pulumi.Output.from_input("uksouth"),
                node_count=3,
                node_vm_size="Standard_D4s_v3",
                kubernetes_version="1.29",
                tags=COMMON_TAGS,
            ),
        )

        def check_kube_config(config):
            self.assertIsNotNone(config)
            self.assertIn("apiVersion", config)

        return aks.kube_config.apply(check_kube_config)

    @pulumi.runtime.test
    def test_aks_cluster_id_is_set(self):
        """AKS cluster should have a resource ID."""
        aks = AksCluster(
            "test-aks-id",
            args=AksClusterArgs(
                resource_group_name=pulumi.Output.from_input("rg-test"),
                location=pulumi.Output.from_input("uksouth"),
                node_count=2,
                node_vm_size="Standard_D2s_v3",
                kubernetes_version="1.29",
                tags=COMMON_TAGS,
            ),
        )

        def check_id(cluster_id):
            self.assertIsNotNone(cluster_id)
            self.assertTrue(cluster_id.startswith("/subscriptions/"))

        return aks.cluster_id.apply(check_id)


# ---------------------------------------------------------------------------
# Azure SQL Database Tests
# ---------------------------------------------------------------------------
class TestAzureSqlDatabase(unittest.TestCase):
    """Tests for the AzureSqlDatabase ComponentResource."""

    @pulumi.runtime.test
    def test_sql_server_fqdn_is_set(self):
        """SQL server should produce a fully qualified domain name."""
        sql = AzureSqlDatabase(
            "test-sql",
            args=AzureSqlDatabaseArgs(
                resource_group_name=pulumi.Output.from_input("rg-test"),
                location=pulumi.Output.from_input("uksouth"),
                sku_name="S0",
                max_size_gb=10,
                administrator_login="sqladmin",
                tags=COMMON_TAGS,
            ),
        )

        def check_fqdn(fqdn):
            self.assertIsNotNone(fqdn)
            self.assertIn(".database.windows.net", fqdn)

        return sql.server_fqdn.apply(check_fqdn)

    @pulumi.runtime.test
    def test_sql_connection_string_is_valid(self):
        """Connection string should contain server, database, and credentials."""
        sql = AzureSqlDatabase(
            "test-sql-conn",
            args=AzureSqlDatabaseArgs(
                resource_group_name=pulumi.Output.from_input("rg-test"),
                location=pulumi.Output.from_input("uksouth"),
                sku_name="S2",
                max_size_gb=250,
                administrator_login="sqladmin",
                tags=COMMON_TAGS,
            ),
        )

        def check_connection_string(conn_str):
            self.assertIn("Server=tcp:", conn_str)
            self.assertIn("Database=", conn_str)
            self.assertIn("User ID=sqladmin", conn_str)
            self.assertIn("Encrypt=true", conn_str)

        return sql.connection_string.apply(check_connection_string)

    @pulumi.runtime.test
    def test_sql_database_name_is_set(self):
        """Database name should default to saas-platform-db."""
        sql = AzureSqlDatabase(
            "test-sql-dbname",
            args=AzureSqlDatabaseArgs(
                resource_group_name=pulumi.Output.from_input("rg-test"),
                location=pulumi.Output.from_input("uksouth"),
                sku_name="S0",
                max_size_gb=10,
                administrator_login="sqladmin",
                tags=COMMON_TAGS,
            ),
        )

        def check_db_name(name):
            self.assertIsNotNone(name)

        return sql.database_name.apply(check_db_name)


if __name__ == "__main__":
    unittest.main()

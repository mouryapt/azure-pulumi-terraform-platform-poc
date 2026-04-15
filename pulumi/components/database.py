"""
Azure SQL Database ComponentResource
=====================================
Encapsulates an Azure SQL logical server and a single database for the
SaaS platform's relational data tier. Features:
  - TLS 1.2 minimum
  - Public network access disabled (pair with Terraform private endpoints)
  - Transparent Data Encryption enabled by default
  - Auto-generated administrator password stored as a Pulumi secret

Usage:
    sql = AzureSqlDatabase("my-sql", args=AzureSqlDatabaseArgs(...))
    pulumi.export("fqdn", sql.server_fqdn)
"""

from dataclasses import dataclass
from typing import Dict, Optional

import pulumi
from pulumi import Output, ResourceOptions
import pulumi_azure_native as azure_native
from pulumi_azure_native import sql
import pulumi_random


@dataclass
class AzureSqlDatabaseArgs:
    """Typed arguments for the Azure SQL ComponentResource."""

    resource_group_name: Output[str]
    location: Output[str]
    sku_name: str
    max_size_gb: int
    administrator_login: str
    tags: Dict[str, str]
    database_name: Optional[str] = "saas-platform-db"
    min_capacity: Optional[float] = None


class AzureSqlDatabase(pulumi.ComponentResource):
    """
    A reusable Azure SQL component that provisions a logical server and
    database following SaaS platform security standards:
    - Random strong password for the admin account
    - Public network access disabled
    - Minimum TLS 1.2
    """

    server_fqdn: Output[str]
    database_name: Output[str]
    connection_string: Output[str]
    server_id: Output[str]

    def __init__(
        self,
        name: str,
        args: AzureSqlDatabaseArgs,
        opts: Optional[ResourceOptions] = None,
    ):
        super().__init__("saas-platform:azure:AzureSqlDatabase", name, {}, opts)

        # Generate a strong password — stored as a Pulumi secret automatically
        admin_password = pulumi_random.RandomPassword(
            f"{name}-admin-password",
            length=32,
            special=True,
            override_special="!@#$%^&*()-_=+",
            min_lower=4,
            min_upper=4,
            min_numeric=4,
            min_special=2,
            opts=ResourceOptions(parent=self, additional_secret_outputs=["result"]),
        )

        # Azure SQL logical server
        server = sql.Server(
            f"{name}-server",
            server_name=name,
            resource_group_name=args.resource_group_name,
            location=args.location,
            administrator_login=args.administrator_login,
            administrator_login_password=admin_password.result,
            version="12.0",
            minimal_tls_version="1.2",
            public_network_access=sql.ServerPublicNetworkAccess.DISABLED,
            tags=args.tags,
            opts=ResourceOptions(parent=self),
        )

        # Database on the logical server
        database = sql.Database(
            f"{name}-db",
            database_name=args.database_name,
            server_name=server.name,
            resource_group_name=args.resource_group_name,
            location=args.location,
            sku=sql.SkuArgs(name=args.sku_name),
            max_size_bytes=args.max_size_gb * 1073741824,  # GB to bytes
            requested_backup_storage_redundancy=sql.BackupStorageRedundancy.GEO,
            tags=args.tags,
            opts=ResourceOptions(parent=self),
        )

        # Transparent Data Encryption — enabled by default on newer SQL but
        # we set it explicitly for compliance audit evidence
        tde = sql.TransparentDataEncryption(
            f"{name}-tde",
            database_name=database.name,
            server_name=server.name,
            resource_group_name=args.resource_group_name,
            transparent_data_encryption_name="current",
            state=sql.TransparentDataEncryptionState.ENABLED,
            opts=ResourceOptions(parent=self),
        )

        # Expose outputs
        self.server_fqdn = server.fully_qualified_domain_name
        self.database_name = database.name
        self.server_id = server.id
        self.connection_string = Output.all(
            server.fully_qualified_domain_name,
            database.name,
            admin_password.result,
        ).apply(
            lambda vals: (
                f"Server=tcp:{vals[0]},1433;"
                f"Database={vals[1]};"
                f"User ID={args.administrator_login};"
                f"Password={vals[2]};"
                "Encrypt=true;TrustServerCertificate=false;"
                "Connection Timeout=30;"
            )
        )

        self.register_outputs(
            {
                "server_fqdn": self.server_fqdn,
                "database_name": self.database_name,
                "connection_string": self.connection_string,
                "server_id": self.server_id,
            }
        )

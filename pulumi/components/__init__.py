"""
Reusable Pulumi ComponentResources for the Azure SaaS Platform.

Each component encapsulates a logical grouping of Azure resources
(e.g., an AKS cluster with its node pool, or an Azure SQL server
with its database) behind a clean interface with typed arguments.
"""

from components.aks_cluster import AksCluster, AksClusterArgs
from components.database import AzureSqlDatabase, AzureSqlDatabaseArgs

__all__ = [
    "AksCluster",
    "AksClusterArgs",
    "AzureSqlDatabase",
    "AzureSqlDatabaseArgs",
]

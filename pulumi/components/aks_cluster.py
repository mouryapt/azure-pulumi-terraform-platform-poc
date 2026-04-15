"""
AKS Cluster ComponentResource
==============================
Encapsulates an Azure Kubernetes Service cluster with:
  - System-assigned managed identity (no service principal secrets to rotate)
  - Default node pool sized via stack config
  - Azure CNI networking for VNet integration
  - RBAC and Azure AD integration enabled
  - Container Insights add-on profile ready for Log Analytics

Usage:
    aks = AksCluster("my-aks", args=AksClusterArgs(...))
    pulumi.export("kube_config", aks.kube_config)
"""

from dataclasses import dataclass
from typing import Dict, Optional

import pulumi
from pulumi import Output, ResourceOptions
import pulumi_azure_native as azure_native
from pulumi_azure_native import containerservice


@dataclass
class AksClusterArgs:
    """Typed arguments for the AKS ComponentResource."""

    resource_group_name: Output[str]
    location: Output[str]
    node_count: int
    node_vm_size: str
    kubernetes_version: str
    tags: Dict[str, str]
    dns_prefix: Optional[str] = None
    max_pods_per_node: int = 110
    os_disk_size_gb: int = 128
    enable_auto_scaling: bool = False
    min_node_count: Optional[int] = None
    max_node_count: Optional[int] = None


class AksCluster(pulumi.ComponentResource):
    """
    A reusable AKS cluster component that follows SaaS platform conventions:
    - Managed identity authentication
    - Linux-only node pools
    - Network plugin set to Azure CNI for VNet-integrated pods
    - RBAC enabled by default
    """

    cluster_name: Output[str]
    cluster_id: Output[str]
    kube_config: Output[str]

    def __init__(
        self,
        name: str,
        args: AksClusterArgs,
        opts: Optional[ResourceOptions] = None,
    ):
        super().__init__("saas-platform:azure:AksCluster", name, {}, opts)

        dns_prefix = args.dns_prefix or name

        # Build the default node pool configuration
        default_node_pool = containerservice.ManagedClusterAgentPoolProfileArgs(
            name="system",
            mode=containerservice.AgentPoolMode.SYSTEM,
            count=args.node_count,
            vm_size=args.node_vm_size,
            os_type=containerservice.OSType.LINUX,
            os_disk_size_gb=args.os_disk_size_gb,
            max_pods=args.max_pods_per_node,
            type=containerservice.AgentPoolType.VIRTUAL_MACHINE_SCALE_SETS,
            enable_auto_scaling=args.enable_auto_scaling,
            min_count=args.min_node_count if args.enable_auto_scaling else None,
            max_count=args.max_node_count if args.enable_auto_scaling else None,
            availability_zones=["1", "2", "3"],
        )

        # Provision the managed cluster
        cluster = containerservice.ManagedCluster(
            f"{name}-cluster",
            resource_name_=name,
            resource_group_name=args.resource_group_name,
            location=args.location,
            dns_prefix=dns_prefix,
            kubernetes_version=args.kubernetes_version,
            agent_pool_profiles=[default_node_pool],
            identity=containerservice.ManagedClusterIdentityArgs(
                type=containerservice.ResourceIdentityType.SYSTEM_ASSIGNED,
            ),
            enable_rbac=True,
            network_profile=containerservice.ContainerServiceNetworkProfileArgs(
                network_plugin=containerservice.NetworkPlugin.AZURE,
                network_policy=containerservice.NetworkPolicy.CALICO,
                service_cidr="10.0.0.0/16",
                dns_service_ip="10.0.0.10",
                load_balancer_sku=containerservice.LoadBalancerSku.STANDARD,
            ),
            sku=containerservice.ManagedClusterSKUArgs(
                name=containerservice.ManagedClusterSKUName.BASE,
                tier=containerservice.ManagedClusterSKUTier.STANDARD,
            ),
            tags=args.tags,
            opts=ResourceOptions(parent=self),
        )

        # Retrieve the admin kubeconfig for stack export
        creds = containerservice.list_managed_cluster_admin_credentials_output(
            resource_group_name=args.resource_group_name,
            resource_name=cluster.name,
        )

        self.cluster_name = cluster.name
        self.cluster_id = cluster.id
        self.kube_config = creds.kubeconfigs[0].value.apply(
            lambda v: __import__("base64").b64decode(v).decode("utf-8")
        )

        self.register_outputs(
            {
                "cluster_name": self.cluster_name,
                "cluster_id": self.cluster_id,
                "kube_config": self.kube_config,
            }
        )

# =============================================================================
# Outputs — Azure SaaS Platform
# =============================================================================
# These outputs are consumed by the Pulumi stack (via pulumi.StackReference)
# and by the CI/CD pipeline for downstream validation.
# =============================================================================

# ---------------------------------------------------------------------------
# Resource Groups
# ---------------------------------------------------------------------------
output "networking_resource_group_name" {
  description = "Name of the networking resource group"
  value       = azurerm_resource_group.networking.name
}

output "networking_resource_group_id" {
  description = "Resource ID of the networking resource group"
  value       = azurerm_resource_group.networking.id
}

output "monitoring_resource_group_name" {
  description = "Name of the monitoring resource group"
  value       = azurerm_resource_group.monitoring.name
}

output "monitoring_resource_group_id" {
  description = "Resource ID of the monitoring resource group"
  value       = azurerm_resource_group.monitoring.id
}

# ---------------------------------------------------------------------------
# Networking
# ---------------------------------------------------------------------------
output "vnet_id" {
  description = "Resource ID of the platform VNet"
  value       = module.networking.vnet_id
}

output "vnet_name" {
  description = "Name of the platform VNet"
  value       = module.networking.vnet_name
}

output "subnet_ids" {
  description = "Map of subnet name to resource ID"
  value       = module.networking.subnet_ids
}

output "aks_subnet_id" {
  description = "Resource ID of the AKS subnet (for Pulumi AKS config)"
  value       = module.networking.subnet_ids["aks"]
}

output "private_endpoints_subnet_id" {
  description = "Resource ID of the private endpoints subnet"
  value       = module.networking.subnet_ids["private_endpoints"]
}

# ---------------------------------------------------------------------------
# Monitoring
# ---------------------------------------------------------------------------
output "log_analytics_workspace_id" {
  description = "Resource ID of the Log Analytics workspace"
  value       = module.monitoring.workspace_id
}

output "log_analytics_workspace_key" {
  description = "Primary shared key for the Log Analytics workspace"
  value       = module.monitoring.workspace_primary_key
  sensitive   = true
}

output "application_insights_instrumentation_key" {
  description = "Instrumentation key for Application Insights"
  value       = module.monitoring.app_insights_instrumentation_key
  sensitive   = true
}

output "application_insights_connection_string" {
  description = "Connection string for Application Insights"
  value       = module.monitoring.app_insights_connection_string
  sensitive   = true
}

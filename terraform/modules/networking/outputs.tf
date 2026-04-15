# =============================================================================
# Networking Module — Outputs
# =============================================================================

output "vnet_id" {
  description = "Resource ID of the virtual network"
  value       = azurerm_virtual_network.main.id
}

output "vnet_name" {
  description = "Name of the virtual network"
  value       = azurerm_virtual_network.main.name
}

output "subnet_ids" {
  description = "Map of subnet name (purpose) to resource ID"
  value = {
    for key, subnet in azurerm_subnet.subnets : key => subnet.id
  }
}

output "nsg_ids" {
  description = "Map of subnet name (purpose) to NSG resource ID"
  value = {
    for key, nsg in azurerm_network_security_group.subnets : key => nsg.id
  }
}

output "private_dns_zone_ids" {
  description = "Map of service to private DNS zone resource ID"
  value = {
    sql      = azurerm_private_dns_zone.sql.id
    blob     = azurerm_private_dns_zone.blob.id
    keyvault = azurerm_private_dns_zone.keyvault.id
  }
}

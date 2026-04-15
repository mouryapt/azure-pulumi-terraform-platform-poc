# =============================================================================
# Networking Module — VNet, Subnets, NSGs, Private DNS Zones
# =============================================================================
# Provides the network foundation for the SaaS platform:
#   - Hub VNet with environment-specific address space
#   - Subnets for AKS, App Service, data tier, and private endpoints
#   - NSGs with least-privilege rules per subnet
#   - Private DNS zones for SQL and Storage private endpoints
# =============================================================================

# ---------------------------------------------------------------------------
# Virtual Network
# ---------------------------------------------------------------------------
resource "azurerm_virtual_network" "main" {
  name                = "vnet-${var.project_name}-${var.environment}"
  location            = var.location
  resource_group_name = var.resource_group_name
  address_space       = var.vnet_address_space
  tags                = var.tags
}

# ---------------------------------------------------------------------------
# Subnets — dynamically created from the subnet_config map
# ---------------------------------------------------------------------------
resource "azurerm_subnet" "subnets" {
  for_each = var.subnet_config

  name                 = "snet-${each.key}-${var.project_name}-${var.environment}"
  resource_group_name  = var.resource_group_name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = [each.value.address_prefix]
  service_endpoints    = each.value.service_endpoints

  # App Service requires delegation for VNet integration
  dynamic "delegation" {
    for_each = each.key == "appservice" ? [1] : []
    content {
      name = "appservice-delegation"
      service_delegation {
        name    = "Microsoft.Web/serverFarms"
        actions = ["Microsoft.Network/virtualNetworks/subnets/action"]
      }
    }
  }
}

# ---------------------------------------------------------------------------
# Network Security Groups — one per subnet with tailored rules
# ---------------------------------------------------------------------------
resource "azurerm_network_security_group" "subnets" {
  for_each = var.subnet_config

  name                = "nsg-${each.key}-${var.project_name}-${var.environment}"
  location            = var.location
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

# Deny all inbound internet traffic by default (overridden per-subnet below)
resource "azurerm_network_security_rule" "deny_all_inbound" {
  for_each = var.subnet_config

  name                        = "DenyAllInbound"
  priority                    = 4096
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  source_address_prefix       = "Internet"
  destination_address_prefix  = "*"
  resource_group_name         = var.resource_group_name
  network_security_group_name = azurerm_network_security_group.subnets[each.key].name
}

# Allow HTTPS inbound to the App Service subnet from the AKS subnet
resource "azurerm_network_security_rule" "allow_aks_to_appservice" {
  count = contains(keys(var.subnet_config), "appservice") ? 1 : 0

  name                        = "AllowAksToAppServiceHTTPS"
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefix       = var.subnet_config["aks"].address_prefix
  destination_address_prefix  = var.subnet_config["appservice"].address_prefix
  resource_group_name         = var.resource_group_name
  network_security_group_name = azurerm_network_security_group.subnets["appservice"].name
}

# Allow SQL traffic from AKS and App Service to the data subnet
resource "azurerm_network_security_rule" "allow_sql_inbound" {
  count = contains(keys(var.subnet_config), "data") ? 1 : 0

  name                        = "AllowSqlFromCompute"
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "1433"
  source_address_prefixes     = [
    var.subnet_config["aks"].address_prefix,
    var.subnet_config["appservice"].address_prefix,
  ]
  destination_address_prefix  = var.subnet_config["data"].address_prefix
  resource_group_name         = var.resource_group_name
  network_security_group_name = azurerm_network_security_group.subnets["data"].name
}

# Associate NSGs with subnets
resource "azurerm_subnet_network_security_group_association" "subnets" {
  for_each = var.subnet_config

  subnet_id                 = azurerm_subnet.subnets[each.key].id
  network_security_group_id = azurerm_network_security_group.subnets[each.key].id
}

# ---------------------------------------------------------------------------
# Private DNS Zones — for private endpoint resolution
# ---------------------------------------------------------------------------
resource "azurerm_private_dns_zone" "sql" {
  name                = "privatelink.database.windows.net"
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

resource "azurerm_private_dns_zone" "blob" {
  name                = "privatelink.blob.core.windows.net"
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

resource "azurerm_private_dns_zone" "keyvault" {
  name                = "privatelink.vaultcore.azure.net"
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

# Link DNS zones to the VNet so pods/apps can resolve private endpoints
resource "azurerm_private_dns_zone_virtual_network_link" "sql" {
  name                  = "vnetlink-sql"
  resource_group_name   = var.resource_group_name
  private_dns_zone_name = azurerm_private_dns_zone.sql.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "blob" {
  name                  = "vnetlink-blob"
  resource_group_name   = var.resource_group_name
  private_dns_zone_name = azurerm_private_dns_zone.blob.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "keyvault" {
  name                  = "vnetlink-keyvault"
  resource_group_name   = var.resource_group_name
  private_dns_zone_name = azurerm_private_dns_zone.keyvault.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.tags
}

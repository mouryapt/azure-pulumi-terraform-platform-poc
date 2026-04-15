# =============================================================================
# Production Environment — Azure SaaS Platform
# =============================================================================
# Production-grade configuration with longer log retention,
# separate address space to allow peering with dev for testing.
# =============================================================================

environment  = "prod"
project_name = "saas-platform"
location     = "uksouth"
cost_centre  = "CC-PROD-001"

# Networking — /20 for AKS gives ~4k IPs (handles production pod density)
vnet_address_space              = ["10.2.0.0/16"]
aks_subnet_prefix               = "10.2.0.0/20"
appservice_subnet_prefix        = "10.2.16.0/24"
data_subnet_prefix              = "10.2.17.0/24"
private_endpoints_subnet_prefix = "10.2.18.0/24"

# Monitoring — 90-day retention for production compliance
log_retention_days  = 90
alert_email_address = "platform-ops@saascompany.co.uk"

# =============================================================================
# Dev Environment — Azure SaaS Platform
# =============================================================================
# Lower-cost resources for development and integration testing.
# Uses smaller address spaces and shorter log retention.
# =============================================================================

environment  = "dev"
project_name = "saas-platform"
location     = "uksouth"
cost_centre  = "CC-DEV-001"

# Networking — /20 for AKS gives ~4k IPs (sufficient for dev node pool)
vnet_address_space              = ["10.1.0.0/16"]
aks_subnet_prefix               = "10.1.0.0/20"
appservice_subnet_prefix        = "10.1.16.0/24"
data_subnet_prefix              = "10.1.17.0/24"
private_endpoints_subnet_prefix = "10.1.18.0/24"

# Monitoring — 30-day retention for dev (minimum allowed)
log_retention_days  = 30
alert_email_address = "platform-dev@saascompany.co.uk"

# =============================================================================
# Azure SaaS Platform — Root Terraform Configuration
# =============================================================================
# This root module orchestrates the networking and monitoring layers for the
# SaaS platform. Application-layer resources (AKS, SQL, App Services) are
# managed by Pulumi — see ../pulumi/ for those definitions.
#
# State is stored in Azure Blob Storage with state locking via Azure lease.
# =============================================================================

terraform {
  required_version = ">= 1.6.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.85"
    }
  }

  # Remote state in Azure Storage — container must be pre-created
  backend "azurerm" {
    resource_group_name  = "rg-terraform-state"
    storage_account_name = "stsaasplatformtfstate"
    container_name       = "tfstate"
    key                  = "saas-platform.tfstate"
    use_oidc             = true
  }
}

provider "azurerm" {
  features {
    key_vault {
      purge_soft_delete_on_destroy    = false
      recover_soft_deleted_key_vaults = true
    }
    resource_group {
      prevent_deletion_if_contains_resources = true
    }
  }

  # Subscription is set via ARM_SUBSCRIPTION_ID env var or az login context
}

# ---------------------------------------------------------------------------
# Local values — derived naming and tagging
# ---------------------------------------------------------------------------
locals {
  name_prefix = "${var.project_name}-${var.environment}"

  common_tags = {
    environment  = var.environment
    project      = var.project_name
    cost-centre  = var.cost_centre
    managed-by   = "terraform"
    owner        = "platform-engineering"
  }
}

# ---------------------------------------------------------------------------
# Resource Groups for each layer
# ---------------------------------------------------------------------------
resource "azurerm_resource_group" "networking" {
  name     = "rg-net-${local.name_prefix}"
  location = var.location
  tags     = local.common_tags
}

resource "azurerm_resource_group" "monitoring" {
  name     = "rg-mon-${local.name_prefix}"
  location = var.location
  tags     = local.common_tags
}

# ---------------------------------------------------------------------------
# Networking Module — VNet, subnets, NSGs, private endpoints
# ---------------------------------------------------------------------------
module "networking" {
  source = "./modules/networking"

  resource_group_name = azurerm_resource_group.networking.name
  location            = azurerm_resource_group.networking.location
  environment         = var.environment
  project_name        = var.project_name
  vnet_address_space  = var.vnet_address_space

  subnet_config = {
    aks = {
      address_prefix    = var.aks_subnet_prefix
      service_endpoints = ["Microsoft.Sql", "Microsoft.Storage", "Microsoft.KeyVault"]
    }
    appservice = {
      address_prefix    = var.appservice_subnet_prefix
      service_endpoints = ["Microsoft.Sql", "Microsoft.Storage", "Microsoft.KeyVault"]
    }
    data = {
      address_prefix    = var.data_subnet_prefix
      service_endpoints = ["Microsoft.Sql", "Microsoft.Storage"]
    }
    private_endpoints = {
      address_prefix    = var.private_endpoints_subnet_prefix
      service_endpoints = []
    }
  }

  tags = local.common_tags
}

# ---------------------------------------------------------------------------
# Monitoring Module — Log Analytics, Application Insights, alerts
# ---------------------------------------------------------------------------
module "monitoring" {
  source = "./modules/monitoring"

  resource_group_name = azurerm_resource_group.monitoring.name
  location            = azurerm_resource_group.monitoring.location
  environment         = var.environment
  project_name        = var.project_name
  log_retention_days  = var.log_retention_days
  alert_email_address = var.alert_email_address

  tags = local.common_tags
}

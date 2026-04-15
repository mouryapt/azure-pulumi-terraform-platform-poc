# =============================================================================
# Input Variables — Azure SaaS Platform
# =============================================================================
# All variables include descriptions, types, and validation rules.
# Environment-specific values are supplied via .tfvars files.
# =============================================================================

# ---------------------------------------------------------------------------
# General
# ---------------------------------------------------------------------------
variable "project_name" {
  description = "Name of the SaaS platform project, used in resource naming"
  type        = string
  default     = "saas-platform"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,20}$", var.project_name))
    error_message = "Project name must be 3-21 lowercase alphanumeric characters or hyphens, starting with a letter."
  }
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be one of: dev, staging, prod."
  }
}

variable "location" {
  description = "Azure region for all resources"
  type        = string
  default     = "uksouth"

  validation {
    condition     = contains(["uksouth", "ukwest", "northeurope", "westeurope"], var.location)
    error_message = "Location must be a UK or European Azure region."
  }
}

variable "cost_centre" {
  description = "Cost centre code for billing attribution"
  type        = string

  validation {
    condition     = can(regex("^CC-[A-Z]+-[0-9]{3}$", var.cost_centre))
    error_message = "Cost centre must match pattern CC-XXX-000 (e.g., CC-DEV-001)."
  }
}

# ---------------------------------------------------------------------------
# Networking
# ---------------------------------------------------------------------------
variable "vnet_address_space" {
  description = "Address space for the platform VNet (CIDR notation)"
  type        = list(string)
  default     = ["10.1.0.0/16"]

  validation {
    condition     = length(var.vnet_address_space) > 0
    error_message = "At least one address space must be provided."
  }
}

variable "aks_subnet_prefix" {
  description = "CIDR prefix for the AKS subnet"
  type        = string
  default     = "10.1.0.0/20"
}

variable "appservice_subnet_prefix" {
  description = "CIDR prefix for the App Service integration subnet"
  type        = string
  default     = "10.1.16.0/24"
}

variable "data_subnet_prefix" {
  description = "CIDR prefix for the data tier subnet (SQL, Storage)"
  type        = string
  default     = "10.1.17.0/24"
}

variable "private_endpoints_subnet_prefix" {
  description = "CIDR prefix for private endpoint NICs"
  type        = string
  default     = "10.1.18.0/24"
}

# ---------------------------------------------------------------------------
# Monitoring
# ---------------------------------------------------------------------------
variable "log_retention_days" {
  description = "Number of days to retain logs in Log Analytics workspace"
  type        = number
  default     = 30

  validation {
    condition     = var.log_retention_days >= 30 && var.log_retention_days <= 730
    error_message = "Log retention must be between 30 and 730 days."
  }
}

variable "alert_email_address" {
  description = "Email address for Azure Monitor alert notifications"
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$", var.alert_email_address))
    error_message = "Must be a valid email address."
  }
}

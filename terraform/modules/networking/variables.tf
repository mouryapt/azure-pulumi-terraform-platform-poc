# =============================================================================
# Networking Module — Variables
# =============================================================================

variable "resource_group_name" {
  description = "Name of the resource group to deploy networking resources into"
  type        = string
}

variable "location" {
  description = "Azure region for networking resources"
  type        = string
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
}

variable "project_name" {
  description = "Project name used in resource naming"
  type        = string
}

variable "vnet_address_space" {
  description = "Address space for the virtual network"
  type        = list(string)
}

variable "subnet_config" {
  description = "Map of subnet configurations. Key is the subnet purpose (e.g., aks, appservice, data)."
  type = map(object({
    address_prefix    = string
    service_endpoints = list(string)
  }))

  validation {
    condition     = length(var.subnet_config) > 0
    error_message = "At least one subnet must be configured."
  }
}

variable "tags" {
  description = "Tags to apply to all networking resources"
  type        = map(string)
  default     = {}
}

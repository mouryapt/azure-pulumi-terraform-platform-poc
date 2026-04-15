# =============================================================================
# Monitoring Module — Log Analytics, Application Insights, Alert Rules
# =============================================================================
# Centralised observability stack for the SaaS platform:
#   - Log Analytics workspace (all Azure diagnostics flow here)
#   - Application Insights (APM for the App Service and AKS workloads)
#   - Azure Monitor alert rules for critical platform health signals
# =============================================================================

# ---------------------------------------------------------------------------
# Log Analytics Workspace
# ---------------------------------------------------------------------------
resource "azurerm_log_analytics_workspace" "main" {
  name                = "log-${var.project_name}-${var.environment}"
  location            = var.location
  resource_group_name = var.resource_group_name
  sku                 = "PerGB2018"
  retention_in_days   = var.log_retention_days

  # Daily cap prevents runaway costs in dev — set higher for prod
  daily_quota_gb = var.environment == "prod" ? -1 : 5

  tags = var.tags
}

# ---------------------------------------------------------------------------
# Application Insights — workspace-based (modern mode)
# ---------------------------------------------------------------------------
resource "azurerm_application_insights" "main" {
  name                = "appi-${var.project_name}-${var.environment}"
  location            = var.location
  resource_group_name = var.resource_group_name
  workspace_id        = azurerm_log_analytics_workspace.main.id
  application_type    = "web"

  tags = var.tags
}

# ---------------------------------------------------------------------------
# Action Group — email notification target for all alerts
# ---------------------------------------------------------------------------
resource "azurerm_monitor_action_group" "platform_ops" {
  name                = "ag-platform-ops-${var.environment}"
  resource_group_name = var.resource_group_name
  short_name          = "PlatOps"

  email_receiver {
    name          = "platform-ops-email"
    email_address = var.alert_email_address
  }

  tags = var.tags
}

# ---------------------------------------------------------------------------
# Alert: High CPU on AKS nodes (metric alert)
# ---------------------------------------------------------------------------
resource "azurerm_monitor_metric_alert" "aks_high_cpu" {
  name                = "alert-aks-high-cpu-${var.environment}"
  resource_group_name = var.resource_group_name
  scopes              = [azurerm_log_analytics_workspace.main.id]
  description         = "Triggers when average AKS node CPU exceeds 85% for 5 minutes"
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT15M"
  enabled             = var.environment == "prod" ? true : false

  criteria {
    metric_namespace = "Microsoft.OperationalInsights/workspaces"
    metric_name      = "Average_% Processor Time"
    aggregation      = "Average"
    operator         = "GreaterThan"
    threshold        = 85
  }

  action {
    action_group_id = azurerm_monitor_action_group.platform_ops.id
  }

  tags = var.tags
}

# ---------------------------------------------------------------------------
# Alert: High memory usage (metric alert)
# ---------------------------------------------------------------------------
resource "azurerm_monitor_metric_alert" "high_memory" {
  name                = "alert-high-memory-${var.environment}"
  resource_group_name = var.resource_group_name
  scopes              = [azurerm_log_analytics_workspace.main.id]
  description         = "Triggers when average memory usage exceeds 90% for 10 minutes"
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT15M"
  enabled             = var.environment == "prod" ? true : false

  criteria {
    metric_namespace = "Microsoft.OperationalInsights/workspaces"
    metric_name      = "Average_% Used Memory"
    aggregation      = "Average"
    operator         = "GreaterThan"
    threshold        = 90
  }

  action {
    action_group_id = azurerm_monitor_action_group.platform_ops.id
  }

  tags = var.tags
}

# ---------------------------------------------------------------------------
# Alert: HTTP 5xx errors on App Service (scheduled query)
# ---------------------------------------------------------------------------
resource "azurerm_monitor_scheduled_query_rules_alert_v2" "app_service_5xx" {
  name                = "alert-app-5xx-${var.environment}"
  resource_group_name = var.resource_group_name
  location            = var.location
  description         = "Triggers when App Service returns more than 10 5xx errors in 5 minutes"
  severity            = 1
  enabled             = var.environment == "prod" ? true : false

  scopes                   = [azurerm_application_insights.main.id]
  evaluation_frequency     = "PT5M"
  window_duration          = "PT5M"
  target_resource_types    = ["Microsoft.Insights/components"]

  criteria {
    query = <<-QUERY
      requests
      | where resultCode startswith "5"
      | summarize count() by bin(timestamp, 5m)
    QUERY

    time_aggregation_method = "Count"
    operator                = "GreaterThan"
    threshold               = 10

    failing_periods {
      minimum_failing_periods_to_trigger_alert = 1
      number_of_evaluation_periods             = 1
    }
  }

  action {
    action_groups = [azurerm_monitor_action_group.platform_ops.id]
  }

  tags = var.tags
}

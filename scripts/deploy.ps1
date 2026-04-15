<#
.SYNOPSIS
    Deploys the Azure SaaS Platform infrastructure using Terraform and Pulumi.

.DESCRIPTION
    Orchestrates a full platform deployment:
      1. Validates prerequisites (Azure CLI, Terraform, Pulumi, Python)
      2. Deploys networking and monitoring via Terraform
      3. Deploys application platform via Pulumi
      4. Runs post-deployment infrastructure validation

    Includes structured logging, error handling, and rollback guidance.

.PARAMETER Environment
    Target environment: dev or prod.

.PARAMETER SubscriptionId
    Azure subscription ID to deploy into.

.PARAMETER SkipTerraform
    Skip the Terraform deployment stage.

.PARAMETER SkipPulumi
    Skip the Pulumi deployment stage.

.PARAMETER DryRun
    Run plan/preview only without applying changes.

.EXAMPLE
    .\deploy.ps1 -Environment dev -SubscriptionId "00000000-0000-0000-0000-000000000000"

.EXAMPLE
    .\deploy.ps1 -Environment prod -SubscriptionId "00000000-0000-0000-0000-000000000000" -DryRun
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("dev", "prod")]
    [string]$Environment,

    [Parameter(Mandatory = $true)]
    [ValidatePattern("^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")]
    [string]$SubscriptionId,

    [switch]$SkipTerraform,
    [switch]$SkipPulumi,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# ---------------------------------------------------------------------------
# Logging helpers
# ---------------------------------------------------------------------------
$script:LogFile = Join-Path $PSScriptRoot "..\deploy-$Environment-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"

function Write-Log {
    param(
        [string]$Message,
        [ValidateSet("INFO", "WARN", "ERROR", "SUCCESS")]
        [string]$Level = "INFO"
    )
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $entry = "[$timestamp] [$Level] $Message"
    Write-Host $entry -ForegroundColor $(switch ($Level) {
        "INFO"    { "Cyan" }
        "WARN"    { "Yellow" }
        "ERROR"   { "Red" }
        "SUCCESS" { "Green" }
    })
    Add-Content -Path $script:LogFile -Value $entry
}

function Invoke-Step {
    param(
        [string]$Name,
        [scriptblock]$Action
    )
    Write-Log "--- Starting: $Name ---"
    $stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        & $Action
        $stopwatch.Stop()
        Write-Log "--- Completed: $Name (${($stopwatch.Elapsed.TotalSeconds):N1}s) ---" -Level SUCCESS
    }
    catch {
        $stopwatch.Stop()
        Write-Log "--- Failed: $Name after ${($stopwatch.Elapsed.TotalSeconds):N1}s ---" -Level ERROR
        Write-Log "Error: $_" -Level ERROR
        throw
    }
}

# ---------------------------------------------------------------------------
# Prerequisite checks
# ---------------------------------------------------------------------------
function Test-Prerequisites {
    $tools = @(
        @{ Name = "az";        Command = "az --version" },
        @{ Name = "terraform"; Command = "terraform --version" },
        @{ Name = "pulumi";    Command = "pulumi version" },
        @{ Name = "python";    Command = "python --version" }
    )

    foreach ($tool in $tools) {
        try {
            Invoke-Expression $tool.Command | Out-Null
            Write-Log "$($tool.Name) found" -Level INFO
        }
        catch {
            Write-Log "$($tool.Name) is not installed or not in PATH" -Level ERROR
            throw "Missing prerequisite: $($tool.Name)"
        }
    }
}

# ---------------------------------------------------------------------------
# Azure authentication check
# ---------------------------------------------------------------------------
function Confirm-AzureAuth {
    Write-Log "Verifying Azure CLI authentication..."
    $account = az account show --query "{name:name, id:id, state:state}" -o json | ConvertFrom-Json
    if ($account.id -ne $SubscriptionId) {
        Write-Log "Switching to subscription $SubscriptionId..."
        az account set --subscription $SubscriptionId
    }
    Write-Log "Authenticated to subscription: $($account.name) ($SubscriptionId)" -Level SUCCESS
}

# ---------------------------------------------------------------------------
# Terraform deployment
# ---------------------------------------------------------------------------
function Deploy-Terraform {
    $tfDir = Join-Path $PSScriptRoot "..\terraform"
    $varFile = "environments\$Environment.tfvars"

    Push-Location $tfDir
    try {
        Write-Log "Initializing Terraform..."
        terraform init -backend-config="key=saas-platform-$Environment.tfstate" -input=false
        if ($LASTEXITCODE -ne 0) { throw "terraform init failed" }

        Write-Log "Planning Terraform changes..."
        terraform plan -var-file=$varFile -out="tfplan-$Environment" -input=false -detailed-exitcode
        $planExit = $LASTEXITCODE

        if ($planExit -eq 0) {
            Write-Log "No changes detected in Terraform plan" -Level INFO
            return
        }
        elseif ($planExit -eq 1) {
            throw "terraform plan failed with errors"
        }

        # Exit code 2 means changes detected
        if ($DryRun) {
            Write-Log "DRY RUN: Skipping terraform apply" -Level WARN
            return
        }

        Write-Log "Applying Terraform changes..."
        terraform apply -auto-approve -input=false "tfplan-$Environment"
        if ($LASTEXITCODE -ne 0) { throw "terraform apply failed" }

        Write-Log "Terraform deployment complete" -Level SUCCESS
    }
    finally {
        Pop-Location
    }
}

# ---------------------------------------------------------------------------
# Pulumi deployment
# ---------------------------------------------------------------------------
function Deploy-Pulumi {
    $pulumiDir = Join-Path $PSScriptRoot "..\pulumi"

    Push-Location $pulumiDir
    try {
        Write-Log "Setting up Python virtual environment..."
        if (-not (Test-Path ".venv")) {
            python -m venv .venv
        }

        if ($IsWindows -or $env:OS -match "Windows") {
            & .\.venv\Scripts\Activate.ps1
        } else {
            & source ./.venv/bin/activate
        }

        pip install -r requirements.txt --quiet
        if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

        Write-Log "Selecting Pulumi stack: $Environment..."
        pulumi stack select $Environment

        Write-Log "Running Pulumi preview..."
        pulumi preview --diff
        if ($LASTEXITCODE -ne 0) { throw "pulumi preview failed" }

        if ($DryRun) {
            Write-Log "DRY RUN: Skipping pulumi up" -Level WARN
            return
        }

        Write-Log "Deploying with Pulumi..."
        pulumi up --yes --skip-preview
        if ($LASTEXITCODE -ne 0) { throw "pulumi up failed" }

        Write-Log "Exporting Pulumi stack outputs..."
        pulumi stack output --json | Out-File -FilePath "..\pulumi-outputs-$Environment.json" -Encoding UTF8

        Write-Log "Pulumi deployment complete" -Level SUCCESS
    }
    finally {
        Pop-Location
    }
}

# ---------------------------------------------------------------------------
# Post-deployment validation
# ---------------------------------------------------------------------------
function Invoke-Validation {
    $validateScript = Join-Path $PSScriptRoot "validate-infra.py"
    Write-Log "Running infrastructure validation..."
    python $validateScript --environment $Environment --subscription-id $SubscriptionId
    if ($LASTEXITCODE -ne 0) {
        Write-Log "Infrastructure validation FAILED — review output above" -Level ERROR
        throw "Post-deployment validation failed"
    }
    Write-Log "Infrastructure validation PASSED" -Level SUCCESS
}

# ===========================================================================
# Main execution
# ===========================================================================
try {
    Write-Log "========================================="
    Write-Log "SaaS Platform Deployment — $Environment"
    Write-Log "Subscription: $SubscriptionId"
    Write-Log "DryRun: $DryRun"
    Write-Log "========================================="

    Invoke-Step -Name "Prerequisites Check" -Action { Test-Prerequisites }
    Invoke-Step -Name "Azure Authentication" -Action { Confirm-AzureAuth }

    if (-not $SkipTerraform) {
        Invoke-Step -Name "Terraform Deployment" -Action { Deploy-Terraform }
    } else {
        Write-Log "Skipping Terraform deployment (SkipTerraform flag set)" -Level WARN
    }

    if (-not $SkipPulumi) {
        Invoke-Step -Name "Pulumi Deployment" -Action { Deploy-Pulumi }
    } else {
        Write-Log "Skipping Pulumi deployment (SkipPulumi flag set)" -Level WARN
    }

    if (-not $DryRun) {
        Invoke-Step -Name "Infrastructure Validation" -Action { Invoke-Validation }
    }

    Write-Log "========================================="
    Write-Log "Deployment completed successfully" -Level SUCCESS
    Write-Log "Log file: $script:LogFile"
    Write-Log "========================================="
}
catch {
    Write-Log "=========================================" -Level ERROR
    Write-Log "DEPLOYMENT FAILED" -Level ERROR
    Write-Log "Error: $_" -Level ERROR
    Write-Log "Log file: $script:LogFile" -Level ERROR
    Write-Log "=========================================" -Level ERROR
    exit 1
}

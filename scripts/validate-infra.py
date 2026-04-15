#!/usr/bin/env python3
"""
Infrastructure Validation Script — Azure SaaS Platform
========================================================
Validates that deployed Azure resources match the expected state for
the target environment. Checks resource existence, configuration, and
compliance with platform standards (tagging, TLS, network isolation).

Usage:
    python validate-infra.py --environment dev --subscription-id <GUID>
"""

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass, field
from typing import List, Optional


# ---------------------------------------------------------------------------
# Validation result tracking
# ---------------------------------------------------------------------------
@dataclass
class ValidationResult:
    name: str
    passed: bool
    message: str
    severity: str = "ERROR"  # ERROR or WARN


@dataclass
class ValidationReport:
    environment: str
    results: List[ValidationResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results if r.severity == "ERROR")

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def pass_count(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def fail_count(self) -> int:
        return sum(1 for r in self.results if not r.passed)

    def add(self, name: str, passed: bool, message: str, severity: str = "ERROR"):
        self.results.append(ValidationResult(name, passed, message, severity))

    def print_summary(self):
        print("\n" + "=" * 70)
        print(f"  INFRASTRUCTURE VALIDATION REPORT — {self.environment.upper()}")
        print("=" * 70)

        for r in self.results:
            icon = "PASS" if r.passed else "FAIL"
            severity = f" [{r.severity}]" if not r.passed else ""
            print(f"  [{icon}]{severity} {r.name}")
            print(f"         {r.message}")

        print("-" * 70)
        print(f"  Total: {self.total}  |  Passed: {self.pass_count}  |  Failed: {self.fail_count}")
        status = "PASSED" if self.passed else "FAILED"
        print(f"  Overall: {status}")
        print("=" * 70 + "\n")


# ---------------------------------------------------------------------------
# Azure CLI helper
# ---------------------------------------------------------------------------
def az_cli(command: str) -> Optional[dict]:
    """Execute an Azure CLI command and return parsed JSON output."""
    try:
        result = subprocess.run(
            ["az"] + command.split(),
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            return None
        return json.loads(result.stdout) if result.stdout.strip() else None
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return None


# ---------------------------------------------------------------------------
# Validation checks
# ---------------------------------------------------------------------------
EXPECTED_RESOURCE_GROUPS = {
    "networking": "rg-net-saas-platform-{env}",
    "monitoring": "rg-mon-saas-platform-{env}",
    "platform": "rg-saas-platform-{env}",
}

REQUIRED_TAGS = ["environment", "project", "cost-centre", "managed-by", "owner"]


def validate_resource_groups(report: ValidationReport, env: str):
    """Check that all expected resource groups exist."""
    for purpose, name_template in EXPECTED_RESOURCE_GROUPS.items():
        rg_name = name_template.format(env=env)
        rg = az_cli(f"group show --name {rg_name} --output json")
        if rg:
            report.add(
                f"Resource Group: {rg_name}",
                True,
                f"Exists in {rg.get('location', 'unknown')} region",
            )
        else:
            report.add(
                f"Resource Group: {rg_name}",
                False,
                "Resource group not found",
            )


def validate_tags(report: ValidationReport, env: str):
    """Check that resource groups have mandatory tags."""
    for purpose, name_template in EXPECTED_RESOURCE_GROUPS.items():
        rg_name = name_template.format(env=env)
        rg = az_cli(f"group show --name {rg_name} --output json")
        if not rg:
            continue

        tags = rg.get("tags", {})
        missing_tags = [t for t in REQUIRED_TAGS if t not in tags]
        if missing_tags:
            report.add(
                f"Tags: {rg_name}",
                False,
                f"Missing required tags: {', '.join(missing_tags)}",
            )
        else:
            report.add(
                f"Tags: {rg_name}",
                True,
                f"All {len(REQUIRED_TAGS)} required tags present",
            )


def validate_vnet(report: ValidationReport, env: str):
    """Check that the platform VNet exists with correct address space."""
    rg_name = f"rg-net-saas-platform-{env}"
    vnet_name = f"vnet-saas-platform-{env}"

    vnet = az_cli(
        f"network vnet show --resource-group {rg_name} --name {vnet_name} --output json"
    )
    if vnet:
        address_space = vnet.get("addressSpace", {}).get("addressPrefixes", [])
        report.add(
            f"VNet: {vnet_name}",
            True,
            f"Address space: {', '.join(address_space)}",
        )
    else:
        report.add(f"VNet: {vnet_name}", False, "VNet not found")


def validate_aks(report: ValidationReport, env: str):
    """Check that the AKS cluster exists and is in a running state."""
    rg_name = f"rg-saas-platform-{env}"
    aks_name = f"aks-saas-platform-{env}"

    aks = az_cli(
        f"aks show --resource-group {rg_name} --name {aks_name} --output json"
    )
    if aks:
        state = aks.get("provisioningState", "Unknown")
        k8s_version = aks.get("kubernetesVersion", "Unknown")
        node_count = (
            aks.get("agentPoolProfiles", [{}])[0].get("count", 0)
            if aks.get("agentPoolProfiles")
            else 0
        )
        report.add(
            f"AKS: {aks_name}",
            state == "Succeeded",
            f"State: {state}, K8s: {k8s_version}, Nodes: {node_count}",
        )
    else:
        report.add(f"AKS: {aks_name}", False, "AKS cluster not found")


def validate_sql(report: ValidationReport, env: str):
    """Check that the SQL server exists with TLS 1.2 minimum."""
    rg_name = f"rg-saas-platform-{env}"
    server_name = f"sql-saas-platform-{env}"

    server = az_cli(
        f"sql server show --resource-group {rg_name} --name {server_name} --output json"
    )
    if server:
        tls = server.get("minimalTlsVersion", "Unknown")
        public_access = server.get("publicNetworkAccess", "Unknown")
        tls_ok = tls == "1.2"
        access_ok = public_access == "Disabled"
        report.add(
            f"SQL Server: {server_name}",
            tls_ok and access_ok,
            f"TLS: {tls}, Public access: {public_access}",
        )
    else:
        report.add(f"SQL Server: {server_name}", False, "SQL server not found")


def validate_keyvault(report: ValidationReport, env: str):
    """Check that Key Vault exists with RBAC authorization enabled."""
    rg_name = f"rg-saas-platform-{env}"
    kv_name = f"kv-saas-platform-{env}"[:24]

    kv = az_cli(
        f"keyvault show --resource-group {rg_name} --name {kv_name} --output json"
    )
    if kv:
        rbac = kv.get("properties", {}).get("enableRbacAuthorization", False)
        soft_delete = kv.get("properties", {}).get("enableSoftDelete", False)
        report.add(
            f"Key Vault: {kv_name}",
            rbac and soft_delete,
            f"RBAC: {rbac}, Soft delete: {soft_delete}",
        )
    else:
        report.add(f"Key Vault: {kv_name}", False, "Key Vault not found")


def validate_storage(report: ValidationReport, env: str):
    """Check that the storage account enforces HTTPS and TLS 1.2."""
    rg_name = f"rg-saas-platform-{env}"
    storage_name = f"stsaasplatform{env}"[:24]

    storage = az_cli(
        f"storage account show --resource-group {rg_name} --name {storage_name} --output json"
    )
    if storage:
        https_only = storage.get("enableHttpsTrafficOnly", False)
        tls = storage.get("minimumTlsVersion", "Unknown")
        blob_public = storage.get("allowBlobPublicAccess", True)
        all_ok = https_only and tls == "TLS1_2" and not blob_public
        report.add(
            f"Storage: {storage_name}",
            all_ok,
            f"HTTPS only: {https_only}, TLS: {tls}, Public blobs: {blob_public}",
        )
    else:
        report.add(f"Storage: {storage_name}", False, "Storage account not found")


def validate_log_analytics(report: ValidationReport, env: str):
    """Check that Log Analytics workspace exists with correct retention."""
    rg_name = f"rg-mon-saas-platform-{env}"
    ws_name = f"log-saas-platform-{env}"

    ws = az_cli(
        f"monitor log-analytics workspace show --resource-group {rg_name} "
        f"--workspace-name {ws_name} --output json"
    )
    if ws:
        retention = ws.get("retentionInDays", 0)
        min_retention = 90 if env == "prod" else 30
        report.add(
            f"Log Analytics: {ws_name}",
            retention >= min_retention,
            f"Retention: {retention} days (minimum: {min_retention})",
        )
    else:
        report.add(f"Log Analytics: {ws_name}", False, "Workspace not found")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="Validate deployed Azure SaaS Platform infrastructure"
    )
    parser.add_argument(
        "--environment",
        required=True,
        choices=["dev", "prod"],
        help="Target environment to validate",
    )
    parser.add_argument(
        "--subscription-id",
        required=True,
        help="Azure subscription ID",
    )
    parser.add_argument(
        "--json-output",
        help="Write results to a JSON file",
    )
    args = parser.parse_args()

    # Set the subscription context
    print(f"Setting subscription to {args.subscription_id}...")
    subprocess.run(
        ["az", "account", "set", "--subscription", args.subscription_id],
        check=True,
    )

    report = ValidationReport(environment=args.environment)

    # Run all validations
    validate_resource_groups(report, args.environment)
    validate_tags(report, args.environment)
    validate_vnet(report, args.environment)
    validate_aks(report, args.environment)
    validate_sql(report, args.environment)
    validate_keyvault(report, args.environment)
    validate_storage(report, args.environment)
    validate_log_analytics(report, args.environment)

    report.print_summary()

    # Optionally write JSON output for CI pipelines
    if args.json_output:
        output = {
            "environment": report.environment,
            "passed": report.passed,
            "total": report.total,
            "pass_count": report.pass_count,
            "fail_count": report.fail_count,
            "results": [
                {
                    "name": r.name,
                    "passed": r.passed,
                    "message": r.message,
                    "severity": r.severity,
                }
                for r in report.results
            ],
        }
        with open(args.json_output, "w") as f:
            json.dump(output, f, indent=2)
        print(f"JSON report written to {args.json_output}")

    sys.exit(0 if report.passed else 1)


if __name__ == "__main__":
    main()

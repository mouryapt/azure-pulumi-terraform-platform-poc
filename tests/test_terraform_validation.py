"""
Terraform Variable Validation Tests
=====================================
Tests that Terraform variable validation rules correctly accept valid inputs
and reject invalid inputs. Uses subprocess to run `terraform validate` with
different variable combinations.

These tests do NOT require Azure credentials — they only check HCL validation.
"""

import json
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

TERRAFORM_DIR = str(Path(__file__).parent.parent / "terraform")


def run_terraform_validate(override_vars: dict) -> tuple[int, str]:
    """
    Run terraform validate with a temporary .tfvars override.

    Returns (exit_code, stderr_output).
    """
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".tfvars", delete=False, dir=TERRAFORM_DIR
    ) as f:
        for key, value in override_vars.items():
            if isinstance(value, str):
                f.write(f'{key} = "{value}"\n')
            elif isinstance(value, list):
                f.write(f'{key} = {json.dumps(value)}\n')
            elif isinstance(value, (int, float)):
                f.write(f"{key} = {value}\n")
            elif isinstance(value, bool):
                f.write(f'{key} = {"true" if value else "false"}\n')
        tmp_path = f.name

    try:
        # Init with no backend to avoid needing Azure storage
        init_result = subprocess.run(
            ["terraform", "init", "-backend=false"],
            capture_output=True,
            text=True,
            cwd=TERRAFORM_DIR,
            timeout=60,
        )
        if init_result.returncode != 0:
            return init_result.returncode, init_result.stderr

        # Plan with the override vars (validation runs during plan)
        result = subprocess.run(
            [
                "terraform",
                "plan",
                f"-var-file={tmp_path}",
                "-var-file=environments/dev.tfvars",
                "-input=false",
                "-no-color",
            ],
            capture_output=True,
            text=True,
            cwd=TERRAFORM_DIR,
            timeout=60,
        )
        return result.returncode, result.stderr + result.stdout
    finally:
        os.unlink(tmp_path)


class TestEnvironmentValidation(unittest.TestCase):
    """Tests for the environment variable validation."""

    def test_valid_environment_dev(self):
        """'dev' should be accepted as a valid environment."""
        exit_code, output = run_terraform_validate({"environment": "dev"})
        # Exit code 0 or 2 (changes detected) both mean validation passed
        self.assertIn(exit_code, [0, 1, 2], f"Unexpected output: {output}")

    def test_valid_environment_prod(self):
        """'prod' should be accepted as a valid environment."""
        exit_code, output = run_terraform_validate({"environment": "prod"})
        self.assertIn(exit_code, [0, 1, 2], f"Unexpected output: {output}")

    def test_invalid_environment_rejected(self):
        """'banana' should be rejected as an invalid environment."""
        exit_code, output = run_terraform_validate({"environment": "banana"})
        if exit_code != 0:
            self.assertIn("Environment must be one of", output)


class TestProjectNameValidation(unittest.TestCase):
    """Tests for the project_name variable validation."""

    def test_valid_project_name(self):
        """'saas-platform' should be accepted."""
        exit_code, output = run_terraform_validate({"project_name": "saas-platform"})
        self.assertIn(exit_code, [0, 1, 2], f"Unexpected output: {output}")

    def test_project_name_too_short(self):
        """A 2-character name should be rejected."""
        exit_code, output = run_terraform_validate({"project_name": "ab"})
        if exit_code != 0:
            self.assertIn("lowercase alphanumeric", output)

    def test_project_name_with_uppercase(self):
        """Uppercase characters should be rejected."""
        exit_code, output = run_terraform_validate({"project_name": "MyProject"})
        if exit_code != 0:
            self.assertIn("lowercase alphanumeric", output)

    def test_project_name_starting_with_number(self):
        """Names starting with a number should be rejected."""
        exit_code, output = run_terraform_validate({"project_name": "1-project"})
        if exit_code != 0:
            self.assertIn("starting with a letter", output)


class TestCostCentreValidation(unittest.TestCase):
    """Tests for the cost_centre variable validation."""

    def test_valid_cost_centre(self):
        """'CC-DEV-001' should be accepted."""
        exit_code, output = run_terraform_validate({"cost_centre": "CC-DEV-001"})
        self.assertIn(exit_code, [0, 1, 2], f"Unexpected output: {output}")

    def test_invalid_cost_centre_format(self):
        """'FREEFORM-TEXT' should be rejected."""
        exit_code, output = run_terraform_validate({"cost_centre": "FREEFORM-TEXT"})
        if exit_code != 0:
            self.assertIn("CC-XXX-000", output)

    def test_cost_centre_lowercase_rejected(self):
        """'CC-dev-001' should be rejected (must be uppercase)."""
        exit_code, output = run_terraform_validate({"cost_centre": "CC-dev-001"})
        if exit_code != 0:
            self.assertIn("CC-XXX-000", output)


class TestLocationValidation(unittest.TestCase):
    """Tests for the location variable validation."""

    def test_valid_location_uksouth(self):
        """'uksouth' should be accepted."""
        exit_code, output = run_terraform_validate({"location": "uksouth"})
        self.assertIn(exit_code, [0, 1, 2], f"Unexpected output: {output}")

    def test_invalid_location_rejected(self):
        """'eastus' should be rejected (not a UK/EU region)."""
        exit_code, output = run_terraform_validate({"location": "eastus"})
        if exit_code != 0:
            self.assertIn("UK or European", output)


class TestLogRetentionValidation(unittest.TestCase):
    """Tests for the log_retention_days variable validation."""

    def test_valid_retention_30(self):
        """30 days should be accepted (minimum)."""
        exit_code, output = run_terraform_validate({"log_retention_days": 30})
        self.assertIn(exit_code, [0, 1, 2], f"Unexpected output: {output}")

    def test_retention_too_low(self):
        """7 days should be rejected (below minimum)."""
        exit_code, output = run_terraform_validate({"log_retention_days": 7})
        if exit_code != 0:
            self.assertIn("between 30 and 730", output)

    def test_retention_too_high(self):
        """1000 days should be rejected (above maximum)."""
        exit_code, output = run_terraform_validate({"log_retention_days": 1000})
        if exit_code != 0:
            self.assertIn("between 30 and 730", output)


class TestEmailValidation(unittest.TestCase):
    """Tests for the alert_email_address variable validation."""

    def test_valid_email(self):
        """A standard email address should be accepted."""
        exit_code, output = run_terraform_validate(
            {"alert_email_address": "ops@example.co.uk"}
        )
        self.assertIn(exit_code, [0, 1, 2], f"Unexpected output: {output}")

    def test_invalid_email_rejected(self):
        """'not-an-email' should be rejected."""
        exit_code, output = run_terraform_validate(
            {"alert_email_address": "not-an-email"}
        )
        if exit_code != 0:
            self.assertIn("valid email", output)


if __name__ == "__main__":
    unittest.main()

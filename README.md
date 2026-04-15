# Azure Platform Engineering POC — Terraform + Pulumi

Multi-tool Infrastructure-as-Code platform for a UK SaaS company running on Microsoft Azure.
Demonstrates enterprise-grade IaC patterns using **Terraform** (declarative modules) and
**Pulumi** (Python component resources), orchestrated through **Azure DevOps YAML Pipelines**
and **GitHub Actions**.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                        Azure DevOps / GitHub Actions                 │
│  ┌─────────────┐   ┌──────────────┐   ┌──────────────────────────┐  │
│  │  Lint Stage  │──▶│  Plan Stage  │──▶│  Apply Stage (gated)     │  │
│  └─────────────┘   └──────────────┘   └──────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────┘
                                │
                ┌───────────────┴───────────────┐
                ▼                               ▼
   ┌────────────────────┐          ┌────────────────────┐
   │     Terraform       │          │      Pulumi         │
   │  (Networking +      │          │  (AKS + SQL +       │
   │   Monitoring)       │          │   App Services)     │
   └────────┬───────────┘          └────────┬───────────┘
            │                               │
            ▼                               ▼
┌──────────────────────────────────────────────────────────────────────┐
│                          Azure Subscription                          │
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐   │
│  │ Resource Group│  │ Resource Group│  │   Resource Group          │   │
│  │  rg-net-*    │  │  rg-mon-*    │  │   rg-platform-*           │   │
│  │              │  │              │  │                            │   │
│  │ ┌──────────┐│  │ ┌──────────┐ │  │ ┌────────┐ ┌───────────┐ │   │
│  │ │  VNet    ││  │ │Log Analyt│ │  │ │  AKS   │ │ Azure SQL │ │   │
│  │ │  + Subs  ││  │ │ics + App │ │  │ │Cluster │ │  Server   │ │   │
│  │ │  + NSGs  ││  │ │ Insights │ │  │ └────────┘ └───────────┘ │   │
│  │ └──────────┘│  │ └──────────┘ │  │                            │   │
│  │ ┌──────────┐│  │ ┌──────────┐ │  │ ┌────────┐ ┌───────────┐ │   │
│  │ │ Private  ││  │ │  Alert   │ │  │ │Storage │ │ Key Vault │ │   │
│  │ │Endpoints ││  │ │  Rules   │ │  │ │Account │ │           │ │   │
│  │ └──────────┘│  │ └──────────┘ │  │ └────────┘ └───────────┘ │   │
│  └──────────────┘  └──────────────┘  │                            │   │
│                                       │ ┌────────┐ ┌───────────┐ │   │
│                                       │ │App Svc │ │ App Svc   │ │   │
│                                       │ │ Plan   │ │           │ │   │
│                                       │ └────────┘ └───────────┘ │   │
│                                       └──────────────────────────┘   │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Features

- **Dual IaC engines** — Terraform modules for networking/monitoring, Pulumi component resources for application platform
- **Environment promotion** — Separate `dev` and `prod` configurations with variable isolation
- **Multi-stage CI/CD** — Azure DevOps YAML pipelines with approval gates and GitHub Actions for linting/testing
- **Reusable pipeline templates** — Parameterised Terraform and Pulumi stage templates
- **Sentinel policies** — Enforce mandatory tagging and VM size restrictions
- **PowerShell deployment automation** — Parameterised deployment script with structured logging
- **Infrastructure validation** — Python script to verify deployed resources match expected state
- **Unit tests** — Pulumi component tests with `pulumi.runtime.mocks`, Terraform validation tests
- **Azure best practices** — Private endpoints, NSGs, Key Vault secrets, managed identities, RBAC

---

## Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Terraform | >= 1.6 | Networking and monitoring modules |
| Pulumi | >= 3.0 | Application platform resources |
| Python | >= 3.10 | Pulumi runtime, validation scripts, tests |
| PowerShell | >= 7.0 | Deployment automation |
| Azure CLI | >= 2.55 | Authentication and resource inspection |

---

## Quick Start

### 1. Authenticate to Azure

```bash
az login
az account set --subscription "<SUBSCRIPTION_ID>"
```

### 2. Deploy networking and monitoring with Terraform

```bash
cd terraform
terraform init -backend-config="environments/dev.tfvars"
terraform plan -var-file="environments/dev.tfvars" -out=tfplan
terraform apply tfplan
```

### 3. Deploy application platform with Pulumi

```bash
cd pulumi
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pulumi stack select dev
pulumi up --yes
```

### 4. Validate infrastructure

```bash
python scripts/validate-infra.py --environment dev --subscription-id "<SUBSCRIPTION_ID>"
```

---

## Project Structure

```
azure-pulumi-terraform-platform-poc/
├── pulumi/                          # Pulumi Python IaC
│   ├── Pulumi.yaml                  # Project definition
│   ├── Pulumi.dev.yaml              # Dev stack config
│   ├── Pulumi.prod.yaml             # Prod stack config
│   ├── __main__.py                  # Main entry point
│   ├── components/                  # Reusable ComponentResources
│   │   ├── aks_cluster.py
│   │   └── database.py
│   └── requirements.txt
├── terraform/                       # Terraform IaC
│   ├── main.tf                      # Root config
│   ├── variables.tf                 # Input variables
│   ├── outputs.tf                   # Outputs
│   ├── environments/                # Per-environment tfvars
│   │   ├── dev.tfvars
│   │   └── prod.tfvars
│   └── modules/
│       ├── networking/              # VNet, subnets, NSGs
│       └── monitoring/              # Log Analytics, alerts
├── pipelines/                       # Azure DevOps YAML
│   ├── azure-pipelines.yml
│   └── templates/
│       ├── terraform-stage.yml
│       └── pulumi-stage.yml
├── scripts/
│   ├── deploy.ps1                   # PowerShell deployment
│   └── validate-infra.py            # Post-deploy validation
├── policies/sentinel/               # HashiCorp Sentinel
│   ├── enforce-tagging.sentinel
│   └── restrict-vm-sizes.sentinel
├── tests/
│   ├── test_pulumi_components.py
│   └── test_terraform_validation.py
└── .github/workflows/ci.yml        # GitHub Actions
```

---

## Environments

| Environment | Purpose | AKS Node Count | SQL SKU | App Service Plan |
|-------------|---------|----------------|---------|-----------------|
| `dev` | Development & testing | 2 | S0 | B1 |
| `prod` | Production workloads | 5 | S2 | P1v3 |

---

## Sentinel Policies

| Policy | Enforcement | Description |
|--------|-------------|-------------|
| `enforce-tagging` | hard-mandatory | All resources must have `environment`, `project`, and `cost-centre` tags |
| `restrict-vm-sizes` | soft-mandatory | Only approved VM sizes for AKS node pools |

---

## License

Internal use only — proprietary SaaS platform infrastructure.

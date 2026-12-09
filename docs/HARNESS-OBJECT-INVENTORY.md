# Harness object inventory

Project: `shemer_test` (organization `default`). Identifiers only. No secret values.

## Created

| Type | Identifier | Storage | Validation | Notes |
|---|---|---|---|---|
| Pipeline | `ecommerce_delivery_demo` | Inline | Accepted by the tenant on create | CI stage `Build_Test` (Lint, Tests_Coverage, Build_and_Push). No STO, CD or approval stages yet. Repo file removed; the Harness copy is still to be deleted. |

## Referenced, not created

| Type | Identifier | Used by |
|---|---|---|
| Git connector | `shemer_github` (deleted from Harness later; the demo uses `shemer_github_account`) | Pipeline codebase (`repoName: coderabbit-test`) |
| Registry connector | `ahemer_ghcr` | `Build_and_Push` step (`repo: shemreader/ecommerce-api`) |
| Kubernetes connector | `k8s_cluster` | Planned deploy stages |
| AI model connector | `shemer_OpenAI` | Planned Worker Agent |
| Delegate | `shemer-delegate` | Connectors |
| Secrets | `shemer_git_token`, `openai_key` | Connectors |

## Planned, not created

| Type | Plan identifier | Blocker |
|---|---|---|
| Service | `ecommerce-api` | Needs manifests in a Git repo (see account prerequisites) |
| Environment | `demo-staging`, `demo-production-sim` | Not started |
| Infrastructure | `k8s-staging`, `k8s-production-sim` | Not started. Namespaces `ecommerce-staging` and `ecommerce-production-sim` must exist first (`scripts/install-demo-namespace.sh`). |
| Triggers | `pr-validation`, `main-release` | Need the remote pipeline |
| Agents | Autofix, Manifest Remediator | Not verified in the tenant |
| Policy set | `demo-agent-governance` | Not verified |
| Project | `harness_ecommerce_demo` | Not created. The user chose `shemer_test`. |

## Update 2026-12-06: Helm and the two client stories

Checked live in `shemer_test` on 2026-12-06.

| Type | Identifier | State | Used by |
|---|---|---|---|
| Git connector | `shemer_github_account` (`ecommerce_demo_git` still exists in Harness; delete declined) | Exists, SUCCESS | Pipeline clone, service chart |
| Registry connector | `ahemer_ghcr` | Exists, SUCCESS | Image push, service artifact |
| Kubernetes connector | `k8s_cluster` | Exists, SUCCESS | All stages |
| Docker Hub connector | `account.Docker_Hub_Public` | Exists, SUCCESS | Step images |
| OpenAI connector | `shemer_OpenAI` | Exists, SUCCESS | Story 2 AI security scan |
| Service | `ecommerce_api` | Exists. **Update** to the Helm chart: `.harness/services/ecommerce_api.yaml` | Deploy stages |
| Environment / infra | `demo_staging` / `k8s_staging` | Exists | Staging |
| Environment / infra | `demo_production_sim` / `k8s_production_sim` | Exists | Production-sim |
| Template | `setupPython@1.0.1`, `ca_ci_failure_check@1.0.0` | Exist (the story pipelines do not use `ca_ci_failure_check`) | CI stage |
| Secrets | `shemer_git_token`, `openai_key` | Exist (values not read) | Trivy pull, AI steps |
| Policies / policy sets | `ecommerce_security_gate`, `ecommerce_release_gate`, `ecommerce_auto_approval`, `ecommerce_canary_gate` | **To create** (`.harness/policies/policy-sets.yaml`) | OPA gates |
| Pipelines | `ecommerce_story1`, `ecommerce_story2` (remote, loaded from `main`) | Exist | Client demos |
| Jira / ServiceNow connectors | none | Not in the account | Replaced by Harness approval |


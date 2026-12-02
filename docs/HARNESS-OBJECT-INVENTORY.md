# Harness object inventory

Project: `shemer_test` (organization `default`). Identifiers only. No secret values.

## Created

| Type | Identifier | Storage | Validation | Notes |
|---|---|---|---|---|
| Pipeline | `ecommerce_delivery_demo` | Inline | Accepted by the tenant on create | CI stage `Build_Test` (Lint, Tests_Coverage, Build_and_Push). No STO, CD or approval stages yet. |

## Referenced, not created

| Type | Identifier | Used by |
|---|---|---|
| Git connector | `shemer_github` | Pipeline codebase (`repoName: coderabbit-test`) |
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

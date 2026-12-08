# Account prerequisites

Status key: `AVAILABLE` (verified), `MISSING`, `NEEDS-USER-INPUT`, `NOT-VERIFIED` (checked
in the plan but not reachable through the tools used so far).

Checked on 2026-12-02 in organization `default`, project `shemer_test`.

## Harness account and project

| Item | Status | Evidence |
|---|---|---|
| Harness API access (tested with the PAT in the project's `.mcp.json`) | AVAILABLE | Read and write calls succeed |
| Organization `default` | AVAILABLE | Listed |
| Project `shemer_test` | AVAILABLE | Chosen by the user |
| Project `harness_ecommerce_demo` from the plan | NOT-VERIFIED | Not created. The user chose `shemer_test`. |
| Remote pipeline storage (Git) | NEEDS-USER-INPUT | The Git repo is public (see below). Pushing needs approval. |

## Connectors (project `shemer_test`)

| Plan role | Connector | Live test | Status |
|---|---|---|---|
| Git | `shemer_github` (repo `shemreader/coderabbit-test`, delegate `shemer-delegate`; later replaced by `shemer_github_account`) | SUCCESS (2026-12-02) | AVAILABLE |
| Git (alternative) | `teraskyint` | SUCCESS (2026-12-02) | AVAILABLE, not used |
| Container registry | `ahemer_ghcr` (ghcr.io) | SUCCESS (2026-12-02) | AVAILABLE. It uses the Git token as its password, which the plan discourages. Replace with a dedicated credential before a shared demo. |
| Kubernetes | `k8s_cluster` (inherits identity from `shemer-delegate`) | SUCCESS | AVAILABLE. The user confirmed it is a dedicated demo cluster. Namespace-only RBAC is NOT verified. |
| AI model | `shemer_OpenAI` (`gpt-5.5`) | SUCCESS | AVAILABLE. The user chose to keep it. |
| MCP / Git tools | none | n/a | MISSING. Optional in the plan. |

Secrets: `shemer_git_token` (used by the three Git and registry connectors) and `openai_key`
exist. The values were not read. The plan's separate per-purpose secrets are not created yet.

## Delegate

| Item | Status | Evidence |
|---|---|---|
| Delegate `shemer-delegate` (Helm) | AVAILABLE | Listed at account scope; used by the Git and Kubernetes connectors |
| Delegate tagged `ecommerce-demo` | MISSING | The user chose the existing delegate |

## Harness modules and features

| Item | Status | Evidence |
|---|---|---|
| CI pipeline (Build and Run steps, BuildAndPushDockerRegistry) | AVAILABLE | Pipeline `ecommerce_delivery_demo` accepted by the tenant (since removed from the repo) |
| CD (Deployment stages, Kubernetes) | NOT-VERIFIED | No deploy stage created yet |
| STO (Semgrep step) | NOT-VERIFIED | The STO step YAML was not confirmed in the tenant schema |
| Approval step | NOT-VERIFIED | Not created yet |
| OPA Policy as Code | NOT-VERIFIED | Not checked |
| Managed Worker Agent `Autofix` | NOT-VERIFIED | Not visible through the API. The API lists one project agent, `ca_ci_failure_check`. |
| Managed Worker Agent `Manifest Remediator` | NOT-VERIFIED | Not visible through the API. Check the Worker Agent catalog in the UI. |

## Local tools (developer machine)

| Tool | Status | Notes |
|---|---|---|
| Python 3.14 | AVAILABLE | Used for the project venv (`.venv`, inside this folder) |
| Python 3.12 | MISSING locally | The test stage in the Docker image runs 3.12.16 and passes |
| Docker 29.1 | AVAILABLE | Container build and smoke tests pass |
| kubectl | AVAILABLE | Used by `install-demo-namespace.sh` |
| Helm | AVAILABLE (v4.2.4) | Renders and lints the chart in `validate-manifests.sh`; the pipelines download Helm 3.16.4 |
| Semgrep | MISSING locally | `make security-local` falls back to the STO gate |
| uv | MISSING | Not installed. The user asked that nothing be installed system-wide. |

## Git repository

| Item | Status | Evidence |
|---|---|---|
| Local git repo in this folder, branch `main` | AVAILABLE | Commits made locally, nothing pushed |
| Remote repo for the demo | NEEDS-USER-INPUT | `shemreader/coderabbit-test` is **public**, has one branch (`main`), and the account has admin rights. Pushing demo code (including the intentionally unsafe scenario module) there needs approval. |

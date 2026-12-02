# Implementation report

Date: 2026-12-02. Source: `../harness-ecommerce-demo-implementation-plan.md`.
Scope: local project under `demo/harness-ecommerce-delivery-demo/`, plus Harness changes in
project `shemer_test` (org `default`).

## Verified (commands run and results)

| Check | Command | Result |
|---|---|---|
| Lint | `make lint` | PASS. ruff check and format check. |
| Tests and coverage | `make test`, `make coverage` | PASS. 30 passed. Coverage 98.11%. Gate 80%. |
| Tests on Python 3.12 inside container | `docker build --no-cache --target test .` | PASS. Python 3.12.16. 30 passed. Coverage 98.31%. |
| Manifests | `make manifests-validate` | PASS for both overlays. Namespace allowlist, security settings, probe paths. |
| Manifest check catches the seeded defect | `apply-scenario.sh deployment-failure` then validate | FAIL, as expected (2 problems). This required a fix to an earlier check that matched `/readyz` as `/ready`. |
| Container build | `scripts/local-build.sh local` | PASS. Runtime image built. |
| Container security | `docker run --read-only --cap-drop ALL --security-opt no-new-privileges`, UID 10001 | Container starts and serves requests |
| HTTP smoke test | `scripts/run-smoke-tests.sh http://127.0.0.1:18000` | PASS. 5 of 5 checks. |
| Build-failure scenario | `apply-scenario.sh build-failure`, then pytest | 2 failed, 28 passed. Expected failures: `test_bulk_discount_applies_at_threshold`, `test_promo_and_bulk_stack_on_the_subtotal`. |
| Security scenario | `apply-scenario.sh security-finding`, then pytest | 30 passed. Expected: the test suite is not affected. STO is the gate. |
| Scenario reset | `reset-scenario.sh` | PASS. Seeded branches deleted. Only `main` remains. |
| Shell syntax | `bash -n scripts/*.sh` | PASS. shellcheck not installed, so not run. |
| Pipeline YAML parses | Python YAML load | PASS |
| Pipeline accepted by the tenant | `harness_create` pipeline `ecommerce_delivery_demo` | PASS. Created inline in `shemer_test`. |
| Git connector | `test_connection` on `shemer_github` | SUCCESS after the token was fixed |
| Registry connector | `test_connection` on `ahemer_ghcr` | SUCCESS after the token was fixed |
| Git connector 2 | `test_connection` on `teraskyint` | SUCCESS |
| Kubernetes connector | `test_connection` on `k8s_cluster` | SUCCESS |
| AI model connector | `test_connection` on `shemer_OpenAI` | SUCCESS |

## Not verified

| Item | Why |
|---|---|
| STO scan (Semgrep) | STO step schema not confirmed in the tenant. Semgrep not installed locally. |
| CI execution in Harness | The pipeline was created but never run. Cloud build infrastructure not confirmed. |
| Build-failure fix by Autofix | Agent not confirmed in the tenant |
| Deployment to `ecommerce-staging` / `production-sim` | No deploy stages yet. No namespaces created. |
| Approval gate | Not created |
| OPA policies | Not checked |
| Managed agents Autofix and Manifest Remediator | Not visible through the API |
| Remote pipeline storage | Needs a repo. The Git repo is public; push not approved. |

## Deviations from the plan

| Plan | Actual | Reason |
|---|---|---|
| Python 3.12 for local work | Python 3.14 venv locally. Python 3.12 in the container. | 3.12 not installed. Installing it system-wide was declined. |
| Namespace manifests in `base/` and applied by Kustomize | Excluded from Kustomize and applied by `install-demo-namespace.sh` | Least privilege. The deploy identity should not create cluster-scoped namespaces. |
| Pipeline in `.harness/` as remote YAML | Created inline in Harness; the file is a draft in `.harness/` | No pushed repo yet |
| Project `harness_ecommerce_demo` | Project `shemer_test` | User decision |
| Delegate tag `ecommerce-demo` | `shemer-delegate` | User decision |
| Registry credential separate from Git | `ahemer_ghcr` still uses the Git token | Not yet changed |
| Uvicorn logs JSON only | App request logs are JSON. uvicorn startup lines are plain text. | uvicorn startup output is not configurable here |

## Changes made in Harness

- Created pipeline `ecommerce_delivery_demo` in `shemer_test` (inline, CI stages only).
- No connectors, secrets, services, environments or infrastructures were created or changed.
- Connector tests were run. They change no configuration.

## Local git history

| Commit | Content |
|---|---|
| `a8dbfb3` | Clean baseline on `main` |
| `e01c7fa` | Scenario patches |
| `aa2ba2f` | Manifest check fix (probe paths anchored to end of line) |
| `73d33d3` | Runbook, docs, pipeline draft and status |

Nothing has been pushed. Hashes are local to this machine.

## Items needing a Harness administrator or your decision

1. Approve pushing the demo repo to `shemreader/coderabbit-test` (public), or name a private repo.
2. Replace the shared Git token. Create dedicated secrets for Git and the registry.
3. Confirm the STO Semgrep step and approve adding it to the pipeline.
4. Add the CD stages, approval, and namespaces after the repo is in place.
5. Confirm the managed Autofix and Manifest Remediator agents in the Worker Agent catalog.
6. Confirm whether the Policy as Code entitlement is enabled.

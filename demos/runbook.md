# Demo runbook

Status: **partial.** The local parts work. The Harness parts that need a pushed repo,
STO, CD, approval and Worker Agents are pending. Do not present this runbook as complete until
`docs/IMPLEMENTATION-REPORT.md` shows those steps as verified.

## 1. Pre-demo checklist

- [x] Local tests, lint, container build and smoke tests pass (see report)
- [x] Connectors `shemer_github`, `ahemer_ghcr`, `k8s_cluster`, `shemer_OpenAI` pass live tests
- [x] Pipeline `ecommerce_delivery_demo` exists in `shemer_test` (CI stages only)
- [ ] Demo repo pushed to a remote the pipeline can clone (needs approval; see report)
- [ ] STO Semgrep step added and verified in the tenant
- [ ] Deploy_Staging, Production_Approval and Deploy_Production_Sim stages added
- [ ] Namespaces `ecommerce-staging` and `ecommerce-production-sim` created
- [ ] Worker Agents Autofix and Manifest Remediator confirmed in the Agent catalog
- [ ] Delegate, cluster and registry credentials replaced with dedicated secrets

## 2. Starting state

- Repo: `main` clean, all scenario branches removed (`git branch` shows only `main`).
- Run `scripts/verify-demo.sh --with-docker` before presenting.

## 3. Scenarios

Each scenario: `scripts/apply-scenario.sh <name>`, run the pipeline, then
`scripts/reset-scenario.sh`.

| Scenario | Expected visible result | Status |
|---|---|---|
| `build-failure` | Pricing tests fail. Autofix proposes a code fix. Rerun passes. | Local failure verified. Agent and CI rerun: pending. |
| `security-finding` | STO reports the Semgrep finding in `app/demo_ops.py`. The pipeline stops before publish. | Local scan not run (Semgrep not installed). STO: pending. |
| `deployment-failure` | Readiness probe returns 404. Manifest Remediator proposes `/ready`. Rollout recovers. | Manifest check fails as expected. Cluster rollout: pending. |

## 4. Reset

`scripts/reset-scenario.sh` returns to `main` and deletes a scenario branch only when it holds
just the seeded commit. Anything else is reported and kept.

## 5. Fallback if a Worker Agent is unavailable

Show the failing test or probe, the patch in `demos/scenarios/`, and the expected fix. Do not
claim an agent ran.

## 6. Troubleshooting

See `docs/TROUBLESHOOTING.md`.

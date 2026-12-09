# Demo runbook

Status: **mostly verified.** Local checks, the Harness setup and story 2 on `main` are verified.
Story 1 has not been run on the current pipeline version, and the three scenarios have not been
run through Harness yet. Details below and in `docs/IMPLEMENTATION-REPORT.md`.

## Customer demo runbooks

Step-by-step scripts, one story per pipeline, each with a full reset:

- [story1-runbook.md](story1-runbook.md): Story 1, `security-finding`. OPA blocks a vulnerable commit before an image exists; the fixed commit goes to production-sim.
- [story2-runbook.md](story2-runbook.md): Story 2, `build-failure`. The AI repairs a pricing bug; the policy still requires a human approval.

## 1. Pre-demo checklist

- [x] Local tests, lint, container build and smoke tests pass (`scripts/verify-demo.sh`, 2026-12-08: 56 tests, 98% coverage)
- [x] Connectors `shemer_github_account`, `ahemer_ghcr`, `k8s_cluster`, `shemer_OpenAI` pass live tests
- [x] Demo repo pushed to `origin/main`; the Harness pipelines clone it
- [x] STO Semgrep step present in both stories; it ran and passed in the story 2 run `wclf5O2YRKKTFEYZ8ugETg`
- [x] Story pipelines written (`.harness/pipelines/story1-traditional-opa.yaml`, `story2-ai-integrated.yaml`) and saved in `shemer_test`
- [x] Service `ecommerce_api` uses the Helm chart from Git through `shemer_github_account` with `repoName`
- [x] OPA policies `ecommerce_security_gate`, `ecommerce_release_gate`, `ecommerce_canary_gate`, `ecommerce_auto_approval` and their four policy sets exist in `shemer_test`
- [x] Namespaces `ecommerce-staging` and `ecommerce-production-sim` exist
- [x] AI steps run as `scripts/ai/ai_decision.py` calls to OpenAI (`shemer_OpenAI`); they are not Harness Worker Agents. The story 2 run executed them: AI autofix, manifest remediation, security review, release-risk review and canary verdict.
- [ ] Story 2 run on clean `main` finished: CI, gates, staging and production-sim passed; the auto-approval policy did not pass on `main` (see section 3), so a human approval step ran.
- [ ] Story 1 run on the current pipeline version
- [ ] Delegate, cluster and registry credentials replaced with dedicated secrets

## 2. Starting state

- Repo: `main` clean, all scenario branches removed (`git branch` shows only `main`).
- Run `scripts/verify-demo.sh --with-docker` before presenting.

## 3. Scenarios

The two client stories and what each scenario shows in each: `docs/DEMO-STORIES.md`.

Each scenario: `scripts/apply-scenario.sh <name>`, run the pipeline, then
`scripts/reset-scenario.sh`.

| Scenario | Expected visible result | Status |
|---|---|---|
| `build-failure` | Pricing tests fail. Autofix proposes a code fix. Rerun passes. | Local failure verified earlier. Harness run through the AI autofix: pending. |
| `security-finding` | Bandit reports B602 HIGH in `app/demo_ops.py`; the OPA publish gate denies before the image is pushed. | Local Bandit run 2026-12-08: B602 HIGH reported; clean `main` after reset. Harness run: pending. |
| `deployment-failure` | Chart value `probes.readinessPath: /readyz`. Story 1: the Helm chart check stops CI. Story 2: AI remediation proposes `/ready` and proves it with the validator. | Chart check fails as expected (local). Stub-model rehearsal of the AI remediation verified. Harness run: pending. |

**Auto-approval on `main`:** a run on `main` compares `HEAD` with `HEAD~1`, which is the last commit. If that commit touched `.harness/`, the policy denies it as a protected path and a human approves. Run story 2 from a branch with an `app/` change to see the no-human path.

## 4. Reset

`scripts/reset-scenario.sh` returns to `main` and deletes a scenario branch only when it holds
just the seeded commit. Anything else is reported and kept.

## 5. Fallback if an AI step is unavailable

If the OpenAI call fails, the AI step reports `fallback` and the pipeline follows the traditional
path (human approval). Show the failing test or probe, the patch in `demos/scenarios/`, and the
expected fix. Do not claim an AI step produced a fix when its status is `fallback`.

## 6. Troubleshooting

See `docs/TROUBLESHOOTING.md`.

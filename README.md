# harness-ecommerce-delivery-demo

A Harness demo: CI, security scanning (STO), Helm delivery to Kubernetes, OPA Policy as Code,
human approval, and AI decision steps, built around one small service, `ecommerce-api`.

Two client stories share the app, the chart and the gates (see `docs/DEMO-STORIES.md`):

1. `.harness/pipelines/story1-traditional-opa.yaml`: traditional delivery, OPA gates, human approval.
2. `.harness/pipelines/story2-ai-integrated.yaml`: story 1 plus AI where a decision is not
   deterministic. AI proposes, policy disposes.

How they were converted from the SE "End2End Delivery Pipeline", and what replaced the
unlicensed steps: `docs/PIPELINE-CONVERSION.md`.

Full plan: `../harness-ecommerce-demo-implementation-plan.md`.
Status: `docs/IMPLEMENTATION-REPORT.md`. Runbook: `demos/runbook.md`.

## Quick start

```bash
scripts/local-setup.sh          # creates .venv in this folder only
scripts/local-test.sh           # ruff + pytest, 80% coverage gate
.venv/bin/uvicorn app.main:app --port 8000
scripts/run-smoke-tests.sh http://127.0.0.1:8000
```

Container and manifests:

```bash
scripts/local-build.sh local    # needs Docker; test stage runs on Python 3.12
scripts/validate-manifests.sh   # helm lint + template + security checks, no cluster needed
helm template ecommerce-api deploy/helm/ecommerce-api -f deploy/helm/ecommerce-api/values-demo_staging.yaml
```

Policies and pipeline helpers:

```bash
docker run --rm -v "$PWD/.harness/policies:/p" openpolicyagent/opa:0.70.0 test /p
.venv/bin/pytest tests/unit/test_pipeline_scripts.py
```

## Layout

| Path | Purpose |
|---|---|
| `app/` | FastAPI service: catalog, pricing, checkout simulation, endpoints |
| `tests/` | Unit tests (pricing, checkout) and API integration tests |
| `Dockerfile` | Multi-stage: `test` (Python 3.12 + pytest), `runtime` (non-root) |
| `deploy/helm/ecommerce-api/` | Helm chart. `values-demo_staging.yaml` (blue-green), `values-demo_production_sim.yaml` (2 replicas for canary), `values-harness.yaml` (image from the pipeline) |
| `deploy/namespaces/` | The two demo namespaces, applied once by `scripts/install-demo-namespace.sh` |
| `security/` | Semgrep rule used by STO and documentation of expected findings |
| `demos/scenarios/` | Patches for the three failure scenarios |
| `scripts/` | Local tasks, scenario apply and reset, namespace install (allowlisted), `probe.py` (smoke and canary traffic), `evidence.py` (OPA payloads), `ai/ai_decision.py` (story 2 AI steps) |
| `.harness/` | Pipelines (v1), service definition, OPA policies with tests |
| `docs/` | Prerequisites, object inventory, architecture, report, troubleshooting |

## Git

Remote: `github.com/shemreader/harness-ecommerce-delivery-demo` (Harness connector
`shemer_github_account`). Scenario branches are created only by `scripts/apply-scenario.sh`.

Story 2 promotes to production-sim without a human when the security and release gates pass
and the AI release-risk review is not high. See `.harness/policies/auto_approval.rego`.

## Safety

- Only `ecommerce-staging` and `ecommerce-production-sim` may be targeted. Production-sim is a
  simulation.
- No secret values are committed. `.env.example` lists names only.
- Tests, the coverage gate, lint, the STO gate, probes and container security settings must
  not be weakened to pass a run.

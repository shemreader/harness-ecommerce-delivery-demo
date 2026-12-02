# harness-ecommerce-delivery-demo

A Harness demo: CI, security scanning (STO), Kubernetes delivery, human approval, and Worker
Agents, built around one small service, `ecommerce-api`.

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
scripts/validate-manifests.sh   # kubectl kustomize + security checks, no cluster needed
```

## Layout

| Path | Purpose |
|---|---|
| `app/` | FastAPI service: catalog, pricing, checkout simulation, endpoints |
| `tests/` | Unit tests (pricing, checkout) and API integration tests |
| `Dockerfile` | Multi-stage: `test` (Python 3.12 + pytest), `runtime` (non-root) |
| `deploy/kubernetes/` | Kustomize base and `staging` / `production-sim` overlays |
| `security/` | Semgrep rule used by STO and documentation of expected findings |
| `demos/scenarios/` | Patches for the three failure scenarios |
| `scripts/` | Local tasks, scenario apply and reset, namespace install (allowlisted) |
| `.harness/` | Harness pipeline-as-code (draft, see status) |
| `docs/` | Prerequisites, object inventory, architecture, report, troubleshooting |

## Git

Local repository on `main`. The clean baseline is committed. Scenario branches are created
only by `scripts/apply-scenario.sh`. Nothing has been pushed.

## Safety

- Only `ecommerce-staging` and `ecommerce-production-sim` may be targeted. Production-sim is a
  simulation.
- No secret values are committed. `.env.example` lists names only.
- Tests, the coverage gate, lint, the STO gate, probes and container security settings must
  not be weakened to pass a run.

# Demo architecture

## Application

`ecommerce-api` is a FastAPI service with static, in-memory data.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/ready` | Readiness |
| GET | `/api/products` | Static catalog |
| POST | `/api/cart/quote` | Subtotal, discount and total (integer cents) |
| POST | `/api/checkout` | Simulated checkout. No charge, no payment provider. |

Pricing rules: promo `DEMO10` takes 10% off. A subtotal of $100.00 or more takes 5% off.
The two discounts stack. Percentages round down.

## Flow

Both story pipelines (`docs/DEMO-STORIES.md`) follow the same flow:

```text
CI:        lint -> tests (80% gate) -> Helm chart check -> Semgrep, Gitleaks, Bandit, OSV
           -> OPA publish gate -> push image to GHCR -> Trivy + SBOM -> OPA image gate
Staging:   blue-green deploy -> smoke test on ecommerce-api-stage -> swap -> smoke test
Approval:  OPA release gate -> human approval (story 2: only when the OPA auto-approval policy denies)
Prod-sim:  baseline probe -> 50% canary -> canary probe -> OPA canary gate -> rolling deploy
```

## Kubernetes

- Helm chart `deploy/helm/ecommerce-api`. Harness deploys it with the Kubernetes deployment
  type (Harness renders the chart and applies it), so blue-green, canary and rolling steps all
  use the same chart. The chart is fetched at the commit the CI stage built.
- Namespaces: `ecommerce-staging`, `ecommerce-production-sim` (simulation only). They are
  created once by `scripts/install-demo-namespace.sh` from `deploy/namespaces/` and are not part
  of the chart, so the deployment identity never needs cluster-scoped rights to create
  namespaces. The chart refuses to render for any other namespace.
- Deployment: 1 replica in staging, 2 in production-sim (so a 50% canary is one pod).
  RollingUpdate, non-root (UID 10001), read-only root filesystem, all capabilities dropped,
  no privilege escalation, seccomp RuntimeDefault, service account token not mounted.
- Probes: readiness `/ready`, liveness `/health`, port 8000.
- Services: ClusterIP `ecommerce-api`, port 80 to 8000. Staging adds `ecommerce-api-stage`
  for blue-green (annotated `harness.io/primary-service` and `harness.io/stage-service`).

## Scenarios

| Branch | Patch | Visible result |
|---|---|---|
| `demo/build-failure` | `demos/scenarios/build-failure.patch` | 2 pricing tests fail |
| `demo/security-finding` | `demos/scenarios/security-finding.patch` | Bandit B602 (HIGH) on `app/demo_ops.py`; the custom Semgrep rule matches too when STO Semgrep is configured with `security/semgrep-demo-rules.yml` |
| `demo/deployment-failure` | `demos/scenarios/deployment-failure.patch` | Chart value `probes.readinessPath: /readyz`. `validate-manifests.sh` fails; in-cluster, readiness would return 404 |

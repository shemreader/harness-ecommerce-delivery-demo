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

```text
PR / main push
  -> Build_Test (lint, tests, 80% coverage gate)           [in pipeline now]
  -> Security_Scan (Semgrep via STO, high = block)          [pending]
  -> Build_and_Push (image tagged by commit SHA)            [in pipeline now]
  -> Deploy_Staging (ecommerce-staging, smoke test)         [pending]
  -> Production_Approval (human)                            [pending]
  -> Deploy_Production_Sim (same image digest)              [pending]
```

## Kubernetes

- Namespaces: `ecommerce-staging`, `ecommerce-production-sim` (simulation only). They are
  created once by `scripts/install-demo-namespace.sh` and are not part of the Kustomize build,
  so the deployment identity never needs cluster-scoped rights to create namespaces.
- Deployment: 1 replica, RollingUpdate, non-root (UID 10001), read-only root filesystem,
  all capabilities dropped, no privilege escalation, seccomp RuntimeDefault, service account
  token not mounted.
- Probes: readiness `/ready`, liveness `/health`, port 8000.
- Service: ClusterIP, port 80 to 8000.

## Scenarios

| Branch | Patch | Visible result |
|---|---|---|
| `demo/build-failure` | `demos/scenarios/build-failure.patch` | 2 pricing tests fail |
| `demo/security-finding` | `demos/scenarios/security-finding.patch` | Semgrep rule matches `app/demo_ops.py` |
| `demo/deployment-failure` | `demos/scenarios/deployment-failure.patch` | `validate-manifests.sh` fails; in-cluster, readiness returns 404 |

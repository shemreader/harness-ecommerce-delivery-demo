# Harness assets

This folder holds the Harness pipeline-as-code for the demo. Status is tracked in
`docs/IMPLEMENTATION-REPORT.md`. Do not treat any file here as production-ready until
its validation result is recorded there.

| File | Status |
|---|---|
| `pipelines/ecommerce-delivery-demo.yaml` | Accepted by the tenant (created inline in `shemer_test`). CI stages only. Not yet run. |
| Security_Scan, Deploy_Staging, approval and Deploy_Production_Sim stages | Pending. Needs tenant schema check and a pushed Git repo. |
| services, environments, infrastructures, triggers, agents | Pending. |

## Target

- Project: `shemer_test` in organization `default`.
- Connectors: `shemer_github` (Git), `ahemer_ghcr` (registry), `k8s_cluster` (Kubernetes),
  `shemer_OpenAI` (AI model). All were tested live and passed.
- Delegate selector: `shemer-delegate`.

## Rules for these files

- No secret values. Reference Harness secrets by identifier only.
- Deployments target only `ecommerce-staging` and `ecommerce-production-sim`.
- Pipelines for pull requests must never include a deploy stage.

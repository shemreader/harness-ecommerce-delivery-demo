# Harness assets

This folder holds the Harness pipeline-as-code for the demo. Status is tracked in
`docs/IMPLEMENTATION-REPORT.md`. Do not treat any file here as production-ready until
its validation result is recorded there.

| File | Status |
|---|---|
| `pipelines/ecommerce-delivery-demo.yaml` | v1 format, same as `ai_secure_delivery_demo`. Stored inline in `shemer_test` and marked valid by the tenant. Not yet run. |
| Service `ecommerce_api`, environments, infrastructures | Created in `shemer_test`. |
| Triggers, Autofix and Manifest Remediator agents | Pending. |

## Target

- Project: `shemer_test` in organization `default`.
- Connectors: `shemer_github` (Git), `ahemer_ghcr` (registry), `k8s_cluster` (Kubernetes),
  `shemer_OpenAI` (AI model). All were tested live and passed.
- Delegate selector: `shemer-delegate`.

## Rules for these files

- No secret values. Reference Harness secrets by identifier only.
- Deployments target only `ecommerce-staging` and `ecommerce-production-sim`.
- Pipelines for pull requests must never include a deploy stage.

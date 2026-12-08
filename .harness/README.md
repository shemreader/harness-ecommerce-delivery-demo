# Harness assets

| Path | What | Status |
|---|---|---|
| `pipelines/story1-traditional-opa.yaml` | Story 1, v1 format. Traditional delivery with OPA gates. | New. Not yet saved in the tenant. |
| `pipelines/story2-ai-integrated.yaml` | Story 2, v1 format. Story 1 plus AI decision steps. | New. Not yet saved in the tenant. |
| `pipelines/ecommerce-delivery-demo.yaml` | Earlier pipeline `ecommerce_delivery_demo` (raw manifests, rolling deploys). | Live in `shemer_test`. The live copy has drifted (python 3.13, `account.Docker_Hub_Public`, `build_mode` input). |
| `services/ecommerce_api.yaml` | Service `ecommerce_api` with the Helm chart manifest. | To apply. The live service still points at `deploy/kubernetes/base/*`, which this branch removes. |
| `policies/` | 4 OPA policies, tests, and the policy set definitions. | New. Not yet created in the tenant. |

See `docs/PIPELINE-CONVERSION.md` for the conversion from the SE End2End pipeline and the full
list of project objects, and `docs/DEMO-STORIES.md` for the client stories.

## Target

- Project `shemer_test`, organization `default`.
- Connectors: `shemer_github_account`, `ahemer_ghcr`, `k8s_cluster`, `account.Docker_Hub_Public`,
  `shemer_OpenAI`.
- Secrets: `shemer_git_token`, `openai_key`.

## Order of changes in Harness

1. Merge this branch to `main` on GitHub (the service fetches the chart from Git).
2. Update service `ecommerce_api` from `services/ecommerce_api.yaml`.
3. Create the policies and policy sets from `policies/policy-sets.yaml`.
4. Save the two pipelines (Pipeline Studio, YAML view) and fix anything the validator reports.
5. Run story 1 on clean `main`, then story 2.

The old `ecommerce_delivery_demo` pipeline has not been tested against the Helm service (its
staging rolling deploy now meets the blue-green stage Service). Retire it once the story
pipelines are green.

## Rules for these files

- No secret values. Reference Harness secrets by identifier only.
- Deployments target only `ecommerce-staging` and `ecommerce-production-sim`.
- Pipelines for pull requests must never include a deploy stage.
- Policy changes need passing `opa test` before they are saved in Harness.

# Pipeline conversion: End2End Delivery Pipeline (v0) to the ecommerce v1 pipelines

Source: `new_pipeline.yaml` (the "End2End Delivery Pipeline", Harness SE "Power of the Platform"
demo, v0 format, org `demo`, project `Platform_Engineering`).

Result, both in v1 format for project `shemer_test`:

| File | Story |
|---|---|
| `.harness/pipelines/story1-traditional-opa.yaml` | Traditional delivery, every decision deterministic, OPA Policy as Code gates |
| `.harness/pipelines/story2-ai-integrated.yaml` | Story 1 plus AI where a decision is not deterministic. OPA keeps the last word. |

The source pipeline references about 40 objects that exist only in the SE demo account
(Boutique repo, `proj-web-docker-dev` registry, `org.se_demo_k8s`, Jira and ServiceNow
connectors, chaos experiments, account templates, cosign keys, DB instances). None of them
exist in `shemer_test`. The new pipelines use only the objects listed at the end of this file.

## 1. Licences in this account

Read from the account licence API on 2026-12-06.

| Module | Edition | Status | Used by the new pipelines |
|---|---|---|---|
| CI | Enterprise, 10 committers | Active to 2027-07 | Yes |
| CD | Enterprise, 50 workloads | Active to 2027-07 | Yes (blue-green, canary, rolling, approvals, Continuous Verification) |
| STO | Enterprise | Active to 2027-07 | Yes (Semgrep, Gitleaks, Bandit, OSV, OpenAI scan) |
| Chaos Engineering | Enterprise | Active to 2027-08 | Not yet (needs a chaos infrastructure and experiments, see section 4) |
| IaCM | Enterprise | Active to 2027-07 | No (the demo has no Terraform) |
| Database DevOps | Enterprise | Active to 2027-08 | No (the app has no database) |
| Artifact Registry (HAR) | Enterprise | Active to 2027-08 | Optional (the demo pushes to GHCR, as the existing service expects) |
| Feature Flags (CF) | Enterprise | Active to 2027-08 | No (the app has no flags) |
| FME (Split) | Free trial | Trial ended 2026-10-19 | No |
| Code Repository, IDP, AI SRE | Enterprise | Active | No |
| Policy as Code (OPA) | Platform feature | Available with Enterprise | Yes (4 policy sets) |
| Supply Chain Security (SCS/SSCA) | **Not licensed** | | Replaced |
| Cloud Cost Management (AutoStopping) | **Not licensed** | | Dropped |
| AI Test Automation | **Not licensed** | | Replaced |
| Traceable (API security) | **Not licensed** | | Suggestion only |

Third-party scanners (BlackDuck, Snyk, Wiz, SonarQube, JFrog Xray) also need the vendor's own
licence and a connector or secret. None exist in the account. No Jira or ServiceNow connector
exists either.

Harness SAST and Harness SCA (`HarnessSAST`, `HarnessSCA` steps) do not show up in the account
licences. They are sold as an STO add-on. Confirm with your Harness account team before you
promise them to a client.

## 2. Step-by-step mapping

Legend: **Kept** (same capability, v1 syntax), **Replaced** (no licence or no object, free or
licensed alternative used), **Dropped** (not applicable to the demo app), **Optional**
(licensed, needs setup first).

### Stage "Build - Test - Push" (CI) -> `ci_build_test_secure`

| Original step | Licence | New step | Status | Notes |
|---|---|---|---|---|
| Gitleaks | STO (free scanner) | `secret_gitleaks` (`gitleaksStep`) | Kept | Any secret blocks in the OPA security gate |
| Test Intelligence (Gradle) | CI | `testFinal` (`run-test`, pytest, 80% coverage gate, JUnit report) | Kept | Python app. Test Intelligence can be turned on with `intelligence.disabled: false`. |
| Build Intelligence (Gradle) | CI | `installDependencies` with the pip cache, plus `lint` (ruff) | Replaced | Build Intelligence supports Gradle, Maven and Bazel only |
| BlackDuck SCA | Vendor licence | `sca_osv` (`osvStep`) | Replaced | OSV is free in STO |
| Snyk SCA | Vendor licence | `sca_osv` | Replaced | |
| HarnessSAST | STO add-on, not licensed | `sast_semgrep` + `sast_bandit` | Replaced | |
| Wiz SAST (template) | Vendor licence, template missing | `sast_semgrep` + `sast_bandit` | Replaced | |
| SonarQube SAST | Vendor licence, connector missing | `sast_semgrep` + `lint` | Replaced | |
| Snyk SAST | Vendor licence | `sast_semgrep` + `sast_bandit` | Replaced | |
| Semgrep | STO (free scanner) | `sast_semgrep` | Kept | Custom demo rule in `security/semgrep-demo-rules.yml` |
| (new) | Platform OPA | `publish_security_gate` (Policy step) | Added | Blocks before the image is pushed |
| Push Artifact (to HAR) | HAR | `build_push_ghcr` (`buildAndPushToDocker`, GHCR) | Kept | GHCR matches the `ecommerce_api` service artifact source. HAR is licensed: switch the connector and the service artifact source together if you prefer HAR. |
| SBOM Generation (SCS + Syft + cosign) | SCS, not licensed | `trivy_image_scan` writes a CycloneDX SBOM | Replaced | SBOM is saved in the workspace. For long-term storage, attach it with cosign or upload it (suggestion). |
| SLSA Generation | SCS, not licensed | none | Replaced (suggestion) | Run `cosign attest --type slsaprovenance` in a run step. Needs new cosign key secrets. |
| Artifact Signing (cosign) | SCS, not licensed | none | Replaced (suggestion) | Run `cosign sign --key` in a run step. Needs secrets `cosign_private_key`, `cosign_password`. |
| AIBOM Generation | SCS, not licensed | none | Dropped | The app contains no AI model |
| HarnessSCA (container) | STO add-on, not licensed | `trivy_image_scan` | Replaced | |
| Wiz Container | Vendor licence | `trivy_image_scan` | Replaced | |
| Traceable | Not licensed | none | Replaced (suggestion) | OWASP ZAP (free in STO) against the staging stage service would give a DAST step |
| Aqua Trivy (STO) | STO (free scanner) | `trivy_image_scan` (run step with the Trivy image) | Kept | Run step because the v1 STO step name for Trivy is not confirmed in this tenant. Fixable criticals block; highs warn. |
| JFrog Xray (disabled) | Vendor licence | none | Dropped | Was disabled (`condition: false`) |
| (new) | Platform OPA | `deploy_security_gate` (Policy step) | Added | Blocks any deploy of an image with fixable critical CVEs |

### Stage "Provision Dev Environment" (IACM) -> dropped

| Original step | Licence | Status | Notes |
|---|---|---|---|
| Terraform init, plan, approval, apply | IaCM (licensed) | Dropped | No Terraform in the demo repo. A good extension: provision the two demo namespaces with IaCM. |
| Wiz IaC (template) | Vendor licence | Replaced | `validate-manifests.sh` checks the rendered Helm chart (security context, probes, namespace allowlist, forbidden kinds). `trivy config deploy/helm` is a free addition. |

### Stages "Deploy to Dev" and "Templated Dev Deploy", plus "Deploy to QA" -> `deploy_staging`

The demo has two environments, staging and production-sim (see `CLAUDE.md`: no other
targets). Dev and QA collapse into staging, which keeps the QA stage's blue-green strategy.

| Original step | Licence | New step | Status | Notes |
|---|---|---|---|---|
| SBOM Policy Enforcement, SLSA Verification, Artifact Verification | SCS, not licensed | `deploy_security_gate` in CI | Replaced | Suggestion: `cosign verify` in a run step once signing is added |
| Jira Create / Update | No connector | Approval message and execution history | Replaced | Add a Jira connector if the client uses Jira, then the v1 `approval: uses: jira` step works |
| ServiceNow Create / Update | No connector | same | Replaced | |
| DB Schema Apply / Rollback | DB DevOps (licensed) | none | Dropped | The app keeps data in memory |
| K8s Rolling Deploy (Dev) | CD | `bgDeploy` (`k8sBlueGreenDeployStep`) | Kept (as blue-green) | |
| Templated Dev Deploy (`Standard_K8s_Dev_Deploy`) | Template missing | none | Dropped | Project templates are v0 Golden templates |
| K8s Blue-Green Deploy (QA) | CD | `bgDeploy` | Kept | The chart adds the `-stage` Service when `blueGreen.enabled` |
| Selenium / Playwright / JMeter (account templates) | Templates missing | `smoke_stage`, `smoke_primary` (`scripts/probe.py`) | Replaced | Suggestion: Chaos load test (licensed) or a k6 run step for load |
| AI Test Automation (E2E) | Not licensed | `smoke_stage` | Replaced | |
| Chaos experiments (3) | Chaos (licensed) | none | Optional | Needs a chaos infrastructure and experiments in `shemer_test` |
| K8s BG Swap | CD | `bgSwap` (`k8sBlueGreenSwapServicesSelectorsStep`) | Kept | |
| CCM AutoStopping | Not licensed | none | Dropped | Was disabled |
| Rollback: BG swap / rolling rollback | CD | `bgSwapRollback` | Kept | |
| (new) | | `collect_release_evidence` | Added | Builds the release-gate payload |

### Stage "Approval" -> `approve_production`

| Original step | Licence | New step | Status | Notes |
|---|---|---|---|---|
| Jira Approval | No connector | `approve_prod` (Harness approval) | Replaced | |
| ServiceNow Approval | No connector | `approve_prod` | Replaced | |
| Harness Built-in Approval (disabled) | CD | `approve_prod` | Kept | Story 1: always. Story 2: only when the OPA auto-approval policy denies. |
| (new) | Platform OPA | `release_gate` (Policy step) | Added | |
| (new, story 2) | Platform OPA | `auto_approval` (Policy step, failure ignored) | Added | |

### Stage "Deploy to Prod" -> `deploy_prod_sim`

| Original step | Licence | New step | Status | Notes |
|---|---|---|---|---|
| Supply chain verification group | SCS, not licensed | CI image gate | Replaced | |
| Policy "Block Critical Vulnerabilities" (Custom payload) | Platform OPA | `release_gate` and the two security gates | Kept and extended | Same pattern: Policy step with a custom JSON payload |
| Jira / ServiceNow updates | No connector | none | Replaced | |
| DB Schema Apply | DB DevOps | none | Dropped | |
| K8s Canary Deploy (5%) | CD | `canaryDeploy` (`k8sCanaryDeployStep`, 50% of 2 replicas) | Kept | 50% so one canary pod runs next to one stable pod |
| AI Verify (custom Dynatrace + OpenAI plugin image) | Image and secrets in another account | Story 2: `ai_canary_verdict` | Replaced | Our own AI step, inside the OPA canary gate |
| Continuous Verification | CD | none | Optional | The `Verify` step template does not exist in this account (the save was rejected), so it is left out. See section 4. |
| HTTP check | CD | `canary_probe`, `smoke_prod_sim` | Replaced | Probe of the real service instead of harness.io |
| Chaos CPU Hog | Chaos (licensed) | none | Optional | |
| (new) | | `baseline_probe`, `canary_evidence`, `canary_gate` | Added | Measured promote or roll back |
| Canary Delete, Rolling Deploy | CD | `canaryDelete`, `rollingDeploy` | Kept | |
| ServiceNow transitions | No connector | none | Replaced | |
| Rollback: canary delete, rolling rollback | CD | `canaryDeleteRollback`, `rollingRollback` | Kept | |
| Rollback: DB, ITSM | | none | Dropped | |

### Stage "Feature Release" (FeatureFlag, FME) -> dropped

Was disabled (`condition: false`). FME is a trial that ended on 2026-10-19, and the app has no
feature flags. Harness Feature Flags (CF) is licensed; adding one flag (for example the `DEMO10`
promotion) would let you add a feature-release stage later.

### Pipeline variables

| Original | New |
|---|---|
| `devonly` (Jira/ServiceNow condition) | Removed |
| `OPEN_API_KEY` | Secret `openai_key` (story 2) |
| `DYNATRACE_URL`, `DYNATRACE_PLATFORM_TOKEN` | Not needed |
| `FeatureName` | Removed |
| (new) | Inputs `ref`, `change_freeze`, `ghcr_username`, and `ai_model` (story 2) |

## 3. v1 format notes

- Built-in step names are taken from the tenant's own valid pipelines (`k8sRollingDeployStep`,
  `semgrepStep`, `gitleaksStep`, `banditStep`, `osvStep`, `openAiStep`, `buildAndPushToDocker`,
  `setupPython@1.0.1`, `ca_ci_failure_check@1.0.0`) and from the Harness v1 step library
  (`k8sBlueGreenDeployStep`, `k8sBlueGreenSwapServicesSelectorsStep`, `k8sCanaryDeployStep`,
  `k8sCanaryDeleteStep`, `k8sRollingRollbackStep`).
- The save validator wants `k8sCanaryDeployStep` `instances` as a string (`"50"`).
- Template-based steps (`template:`, `sto:`) take no `if`, `timeout` or `on-failure` in the v1
  schema, so conditional template steps sit inside a `group`.
- Cross-step values travel as output variables. Policy payloads are built by
  `scripts/evidence.py`, so unresolved expressions turn into `null` and the policies deny.
- Steps in one stage share only the workspace, so Helm is installed under `.harness-cache/`.
- Both pipelines are saved in project `shemer_test` (inline) and pass the save validator.

## 4. Optional extensions (licensed, need setup)

| Extension | Module | What to create |
|---|---|---|
| Resilience test in staging | Chaos | Chaos infrastructure on `k8s_cluster`, a pod-delete experiment on `ecommerce-staging`, then a chaos step after `smoke_stage` |
| Continuous Verification | CD | Monitored service for `ecommerce_api` + `demo_production_sim` with a health source, a CV step in the canary group, and an input to switch it on |
| Namespaces as code | IaCM | Workspace with the Terraform Kubernetes provider for the two namespaces |
| Image in HAR | HAR | HAR registry, then change `build_push_ghcr` and the service artifact source |
| Feature release | CF | A flag in the app, then a feature-flag stage |

## 5. Project objects used

Existing in `shemer_test` (checked 2026-12-06):

| Object | Identifier |
|---|---|
| Git connector | `shemer_github_account` with `repoName: harness-ecommerce-delivery-demo` (github.com/shemreader/harness-ecommerce-delivery-demo) |
| Registry connector | `ahemer_ghcr` |
| Kubernetes connector | `k8s_cluster` |
| Docker Hub connector | `account.Docker_Hub_Public` |
| OpenAI connector (story 2) | `shemer_OpenAI` |
| Service | `ecommerce_api` (change its manifest to the Helm chart, see below) |
| Environments / infrastructures | `demo_staging` / `k8s_staging`, `demo_production_sim` / `k8s_production_sim` |
| Secrets | `shemer_git_token` (Trivy pull from GHCR), `openai_key` (story 2) |
| Templates | `setupPython@1.0.1`, `ca_ci_failure_check@1.0.0` (story 2) |
| User group | `_project_all_users` |

To create or change:

| Object | Source file | Why |
|---|---|---|
| Service `ecommerce_api` manifest | `.harness/services/ecommerce_api.yaml` | Switch from the raw manifests to the Helm chart (the old paths no longer exist) |
| 4 policies + 4 policy sets | `.harness/policies/*.rego`, `.harness/policies/policy-sets.yaml` | OPA gates |
| Pipelines | `.harness/pipelines/story1-traditional-opa.yaml`, `story2-ai-integrated.yaml` | |

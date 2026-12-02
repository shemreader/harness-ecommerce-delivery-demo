# CLAUDE.md: ecommerce-api demo guardrails

Source of truth: the implementation plan kept outside this repository (demo/harness-ecommerce-demo-implementation-plan.md).

## Commands

- Setup: `scripts/local-setup.sh` (creates `.venv` in this folder only)
- Lint and tests: `scripts/local-test.sh` or `make lint test coverage`
- Manifests: `scripts/validate-manifests.sh`
- Container: `scripts/local-build.sh` (needs Docker)
- Scenarios: `scripts/apply-scenario.sh <name>` and `scripts/reset-scenario.sh`

## Safety rules

- Never deploy to anything except `ecommerce-staging` and `ecommerce-production-sim`.
- Never commit secrets. Use Harness connectors and the Secret Manager.
- Never push to `main` from automation. Agents work on `agent/*` or `demo/*` branches.
- Never weaken tests, the coverage gate (80%), lint, the STO gate, probes or container
  security settings to make a run pass. Fix the cause.
- Scenario defects live only in `demos/scenarios/*.patch`. Keep `main` green and secure.

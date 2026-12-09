# Two delivery stories for client demos

One application (ecommerce-api), one Helm chart, one Harness project, two pipelines:

| | Story 1: Traditional, Policy as Code | Story 2: AI-integrated |
|---|---|---|
| Pipeline | `ecommerce_story1` | `ecommerce_story2` |
| Image tag | `story1-<run>` | `story2-<run>` |
| Message | Every release decision is codified, tested and auditable | AI handles the judgment calls; policy still has the last word |
| Who decides | Tests, OPA policies, a human approver | Tests, OPA policies, a human **only when policy says so** |
| AI in the loop | None | 5 places, each with a fail-safe |

The core message of story 2: **AI proposes, policy disposes.** The AI never deploys, approves or
merges. Its output is evidence for an OPA policy or for the next deterministic step. If the AI
is unavailable, story 2 behaves exactly like story 1.

## The shared flow

```text
 CI ─────────────────────────────────────────────────────────────────────────────
  lint ─ tests (80% gate) ─ Helm chart check ─ Semgrep ┐
                                               Gitleaks├─ OPA publish gate ─ push image ─ Trivy + SBOM ─ OPA image gate
                                               Bandit  │
                                               OSV     ┘
 Staging (blue-green) ───────────────────────────────────────────────────────────
  deploy stage color ─ smoke test stage service ─ swap ─ smoke + traffic profile ─ release evidence
 Approval ───────────────────────────────────────────────────────────────────────
  OPA release gate ─ human approval
 Production-sim (canary) ────────────────────────────────────────────────────────
  baseline probe ─ 50% canary ─ canary probe ─ OPA canary gate ─ full rollout ─ smoke
                                                      └─ deny → automatic rollback
```

Story 2 adds, in the same places:

| Where | Why fixed rules fall short | AI does | The deterministic control |
|---|---|---|---|
| Initial tests fail | A rule can say "red", not "why" or "how to fix" | Diagnoses and patches the source (never tests or config) | Blocking test run; guardrails reject protected paths and large patches |
| Chart check fails | A validator reports a symptom (`missing /ready`) | Reads the chart and the app routes, proposes the fix, proves it with the same validator | A human merges the patch; the blocking check still fails this run |
| Security scan | Pattern scanners miss logic flaws | OpenAI security scan adds AI findings to STO | OPA security gate. AI findings can only add blockers. |
| Release risk | Rules count lines and paths, not meaning | Rates the change low / medium / high with a reason | OPA auto-approval policy: low or medium risk, confidence ≥ 0.7, ≤ 300 lines, no protected paths (`.harness/`), no AI autofix in the image, live AI verdict. Otherwise a human approves. |
| Canary analysis | Fixed thresholds are noisy for small samples | Compares canary vs baseline per endpoint and recommends promote / rollback | OPA canary gate with hard rails the AI cannot override (5% errors, 3× p95, 50 requests) |

## Scenarios

Prepare each scenario with `scripts/apply-scenario.sh <name>`, push the branch, and run the
pipeline with `ref` set to that branch. Run `scripts/reset-scenario.sh` afterwards.

| Scenario | Story 1 shows | Story 2 shows |
|---|---|---|
| Clean `main` | All four gates pass; a human approves; canary passes the fixed thresholds; full rollout | Same gates. AI rates the change. If the risk is low or medium and the policy agrees: **no human approval needed**. AI canary verdict inside the rails. |
| `build-failure` (pricing bug) | Tests fail; pipeline stops in CI. A developer must fix it. | AI autofix patches `app/pricing.py`; the blocking test run passes. The image now contains a fix that is not in Git yet, so the auto-approval policy **always requires a human** and the approval message shows the autofix status. |
| `security-finding` (`shell=True`) | Bandit reports B602 (STO counts it as critical) and Semgrep 2 high findings; the OPA publish gate denies; no image is pushed | Same block. The AI scan may add more detail. **The AI cannot unblock it.** |
| `deployment-failure` (`/readyz` probe) | Helm chart check fails in CI; nothing is deployed | Chart check fails. AI remediation proposes `readinessPath: /ready`, proves it with the validator, and prints the patch for a pull request. The run still stops. |
| `change_freeze: true` input | OPA release gate denies production-sim | Same. AI risk does not matter during a freeze. |
| AI unavailable (remove the `openai_key` value) | n/a | Every AI step reports `source=fallback`; human approval and fixed canary thresholds apply, as in story 1 |

The canary difference is easiest to explain with the policy tests in
`.harness/policies/tests/canary_gate_test.rego`: 2% client errors on a canary fails story 1's
fixed 1% threshold (a likely false alarm), while story 2 lets the AI judge it inside the 5%
hard rail. A 20% error rate fails in both, whatever the AI says.

## What to show at each step

1. **Pipeline Studio**: the two pipelines side by side. Same stages; story 2 has the extra AI steps.
2. **Policies** (Project Settings > Policies): the four Rego files and their tests. Point out
   that missing evidence denies; nothing passes by default.
3. **A gate evaluation**: open a Policy step in an execution. Show the input JSON and the deny
   messages.
4. **STO Security tab**: findings by scanner for the security scenario.
5. **Approval**: story 1 always waits; story 2's approval message carries the AI risk, reason,
   and confidence, or the step is skipped when policy allowed auto-approval.
6. **Canary**: the baseline and canary probe output, the canary gate input, and the rollback
   when it denies.
7. **Audit**: execution history keeps every policy input, every AI verdict and every approval.

## Key messages

- Policy as Code turns release rules into versioned, unit-tested code (46 Rego tests here).
- AI goes where a decision needs judgment, not everywhere.
- AI output is evidence, not authority. Hard rails stay deterministic.
- Every AI step fails safe to the traditional path.
- The same Helm chart and the same gates serve both stories, so the comparison is fair.

## Before a client session

- Create the policies and policy sets (`.harness/policies/policy-sets.yaml`).
- Update the `ecommerce_api` service to the Helm chart (`.harness/services/ecommerce_api.yaml`).
- Make sure the namespaces exist (`scripts/install-demo-namespace.sh`).
- Run each pipeline once on clean `main` and keep the green executions for screenshots.
- Rehearse with the AI key removed once, so you can show the fallback live if needed.

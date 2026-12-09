# Story 2 runbook: AI repairs a broken build, and policy still decides

Pipeline: **Ecommerce Story 2 - AI Integrated with Policy as Code** (`ecommerce_story2`, project `shemer_test`)
Scenario: `build-failure`
Length: about 35 minutes in front of the customer, plus 10 minutes of preparation.

## The story in one paragraph

A developer changes the bulk-discount rule from `>=` to `>`. Orders of exactly $100.00 lose
their 5% discount, and two unit tests fail. In a traditional pipeline the build is now red and
waits for a developer. Here an AI step reads the failing tests and the source, proposes a patch
to the source only, and the **same blocking test run** proves the patch works. The pipeline
carries the fix into the image and through every gate. Then an OPA policy notices that the image
contains an AI fix that is not in Git yet, and **requires a human approval**. The AI judged the
canary too, but only inside hard limits that the AI cannot change.

**Key message:** AI proposes, policy disposes. The AI never deploys, approves or merges: its
output is evidence for a test or a policy. If the AI is unavailable, the pipeline behaves
exactly like Story 1.

## Verification status

- Rehearsed locally on 2026-12-09:
  - The scenario patch makes `test_bulk_discount_applies_at_threshold` and
    `test_promo_and_bulk_stack_on_the_subtotal` fail.
  - The correct fix makes all 70 tests pass.
  - The production-sim quote for $100.00 returns a 500-cent discount.
- Harness: this whole runbook ran end to end on 2026-12-09 (run 8, `I4AioLbuRFuW5H71IDUZ1Q`,
  21m 57s including 11m 24s waiting for the approval).
  - The AI autofix returned `applied` with 2 changed lines: exactly `>` back to `>=` in
    `app/pricing.py`. The blocking test run passed 70 tests.
  - The auto-approval policy denied as designed, a human approved, the AI canary verdict
    promoted, and the production-sim quote returned `9500`.
  - The run status was **IgnoreFailed**. That status is expected when the auto-approval policy
    denies, as explained in step 11.
  - The reset below then restored the state checked in step 0.
- The AI output varies from run to run. Rehearse once before the first customer, and read the
  **"If the AI does something else"** table in step 6.

## Timing

| Part | Duration |
|---|---|
| Whole run | about 11 minutes, plus the approval (measured: 10m 33s without the approval) |
| CI | about 3 minutes: it includes three AI calls (autofix, security review, release risk); measured 2m 48s |
| OPA publish gate | a few seconds |
| Build, push and scan | about 4 minutes: the image build runs the test suite again; measured 3m 50s |
| OPA image gate | a few seconds |
| Staging | about 1.5 minutes; measured 1m 22s |
| Production-sim | about 2.5 minutes; measured 2m 17s |

---

## Step 0. Before the session (not in front of the customer)

**Explanation.** Start from a clean, known state. The AI steps need the `openai_key` secret.

**What to do.**

```bash
REPO=~/gitprojects/harness/demo/harness-ecommerce-delivery-demo
cd "$REPO"

git checkout main
git pull --ff-only origin main
git status --short                       # expect: no output
git branch -a                            # expect: only main and remotes/origin/main
git ls-remote --heads origin 'demo/*'    # expect: no output
gh pr list --state open                  # expect: no demo pull request

[ -x .venv/bin/python ] || scripts/local-setup.sh
scripts/verify-demo.sh                   # expect: "Summary: 4 passed, 0 failed, 2 skipped."

kubectl get ns ecommerce-staging ecommerce-production-sim
kubectl -n ecommerce-production-sim get deploy -o 'custom-columns=DEPLOYMENT:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'
```

In Harness (project `shemer_test`):

1. **Account Settings > Delegates**: `shemer-delegate` is **Connected**.
2. **Project Settings > Connectors**: test `k8s_cluster`, `shemer_github_account` and `ahemer_ghcr`.
3. **Project Settings > Secrets**: `openai_key` exists. If the OpenAI key has expired, every
   AI step reports `fallback` and you are showing Story 1. See step 6.
4. **Pipelines > Ecommerce Story 2 > Executions**: no run is **Running** or **Waiting**.
5. Open the Story 2 pipeline in Pipeline Studio, and **Project Settings > Policies** in a second tab.

**About the removed "Autofix Agent" step.** A Harness Agent step `autofix_agent` was added to
this pipeline in the Harness UI. It referenced an agent template `autofix` that does not exist
in `shemer_test`, so Harness refused to start any run of Story 2. The step was removed on
2026-12-09. The AI autofix of this story is the separate Run step **AI Autofix diagnose and
patch failing tests**, and it does not depend on that agent.

**Expected results and verification.**

- `git status`, `git ls-remote` and `gh pr list` show nothing for the demo.
- `verify-demo.sh` shows `0 failed`.
- The namespaces exist, the connectors pass, and the secret is listed.

---

## Step 1. Introduce the application and the correct behaviour (2 min)

**Explanation.** `ecommerce-api` is a checkout API. The business rule for this story is:
**orders of $100.00 or more get 5% off**. Show it working in production-sim, because in a few
minutes a change will break exactly this.

**What to do.** In a second terminal:

```bash
kubectl -n ecommerce-production-sim port-forward svc/ecommerce-api 8080:80
```

In the first terminal:

```bash
curl -s -X POST localhost:8080/api/cart/quote \
  -H 'content-type: application/json' \
  -d '{"items":[{"sku":"TSHIRT-BLK-M","quantity":4}]}' | python3 -m json.tool
```

**Expected results and verification.**

- `"subtotal_cents": 10000`, `"discount_cents": 500` and `"total_cents": 9500`.
- The reason is `bulk (5% off orders of $100.00 or more)`.

---

## Step 2. Show where the AI sits, and what limits it (3 min)

**Explanation.** Story 2 is the same pipeline as Story 1, with the same gates, plus AI steps
where a fixed rule cannot make the call. Each AI step has a deterministic control after it.

| Where | AI does | The control that decides |
|---|---|---|
| Tests fail | Diagnoses and patches the source | The blocking test run. Guardrails refuse changes to tests, config, pipelines, dependencies, and patches over 120 lines. |
| Chart check fails | Proposes a chart fix and proves it with the validator | A human merges it |
| Security scan | Adds AI findings | OPA security gate. AI findings can only add blockers. |
| Release risk | Rates the change low, medium or high | OPA auto-approval policy |
| Canary | Recommends promote or roll back | OPA canary gate, with hard limits the AI cannot override |

**What to do.**

1. In Pipeline Studio, show the CI stage steps **Initial Test Run non-blocking**,
   **AI Autofix diagnose and patch failing tests**, and **Unit and Integration Tests with
   Coverage Gate**.
2. In **Project Settings > Policies**, open `ecommerce_auto_approval` and read the conditions
   for skipping a human. Every one of them must hold:
   - a live AI verdict (not fallback)
   - risk low or medium
   - confidence of at least 0.7
   - at most 300 changed lines
   - no file under `.harness/`
   - **no AI autofix in the image**
3. Optional, the same rules in Git:

   ```bash
   cd "$REPO"
   grep -n 'msg :=' .harness/policies/auto_approval.rego
   ```

**Expected results and verification.** The customer sees that the AI's output feeds a test and
a policy, and that the policy text decides.

---

## Step 3. A developer pushes a pricing bug (3 min)

**Explanation.** A one-character change: `>=` becomes `>`. It is easy to miss in a review.
Two tests catch it.

**What to do.**

```bash
cd "$REPO"
scripts/apply-scenario.sh build-failure
git --no-pager show HEAD -- app/pricing.py
.venv/bin/pytest -q tests/unit/test_pricing.py 2>&1 | grep -E '^FAILED|passed|failed'
git push -u origin demo/build-failure
```

**Expected results and verification.**

- The diff shows `-    if subtotal_cents >= BULK_THRESHOLD_CENTS:` and
  `+    if subtotal_cents > BULK_THRESHOLD_CENTS:`.
- pytest fails two tests and prints `2 failed, 12 passed`:

  ```text
  FAILED tests/unit/test_pricing.py::test_bulk_discount_applies_at_threshold
  FAILED tests/unit/test_pricing.py::test_promo_and_bulk_stack_on_the_subtotal
  ```

- `git push` creates the remote branch `demo/build-failure`.

---

## Step 4. Run the AI pipeline on the developer's branch (1 min)

**What to do.**

1. **Pipelines > Ecommerce Story 2 - AI Integrated with Policy as Code > Run**.
2. Leave the pipeline's Git branch as `main`.
3. Set the variables:
   - `ref`: `demo/build-failure`
   - `change_freeze`: `false`
   - `ai_model`: `gpt-4o-mini` (the default)
4. Click **Run Pipeline**.

**Expected results and verification.** A new execution runs on branch `demo/build-failure`.

---

## Step 5. The first test run fails, without stopping the pipeline (1 min)

**Explanation.** The first test run only collects evidence: its exit code and its log. The
real test gate comes later and is not weakened.

**What to do.** Open **Initial Test Run non-blocking** and scroll to the end of the log.

**Expected results and verification.** The log shows the two failing tests from step 3 and
`2 failed, 68 passed`. The step itself is green, because it is non-blocking by design.

---

## Step 6. The AI diagnoses the failure and patches the source (3 min)

**Explanation.** The AI sees the pytest log and the application source. It never sees or
changes tests or configuration. Its patch is checked by guardrails before it is applied.
Applying a patch decides nothing by itself: the next step does.

**What to do.** Open **AI Autofix diagnose and patch failing tests**. Show the log:

1. the line `Autofix applied to the workspace (N changed lines): <diagnosis>`
2. the block `---- applied autofix (not in Git: open a pull request with it) ----`, followed by
   the patch
3. the output variables `AUTOFIX_STATUS`, `AUTOFIX_LINES` and `AUTOFIX_DIAGNOSIS`

**Expected results and verification.**

- `AUTOFIX_STATUS=applied`.
- The patch changes only `app/pricing.py`, turning `>` back into `>=`.
- `AUTOFIX_LINES` is small (about 2).
- The diagnosis names the bulk-discount threshold comparison.

The log of the verified run:

```text
Autofix applied to the workspace (2 changed lines): The discount calculation for bulk discounts is not applied correctly when the subtotal is exactly at the threshold.
output: AUTOFIX_STATUS=applied
output: AUTOFIX_LINES=2
---- applied autofix (not in Git: open a pull request with it) ----
--- a/app/pricing.py
+++ b/app/pricing.py
-    if subtotal_cents > BULK_THRESHOLD_CENTS:
+    if subtotal_cents >= BULK_THRESHOLD_CENTS:
```

**How the patch is made.** The model does not write a diff: models often get diff line counts
and context wrong. It returns a list of edits, each one a piece of text to find and its
replacement. The script applies an edit only if the text occurs exactly once in an allowed
source file, and then produces the patch with `git diff`. So the patch always applies.

**If the AI does something else.** All of these are safe, and each one is a talking point:

| `AUTOFIX_STATUS` | What happened | What happens next | What to say |
|---|---|---|---|
| `applied` | Expected | Continue with step 7 | |
| `rejected` | The guardrails refused the patch: it touched a protected path, or it was over 120 lines | The blocking tests fail; the run stops in CI | "The guardrail just did its job: the AI is not allowed to touch tests or config." |
| `failed` | An edit did not match: its text was missing, empty or found more than once. Nothing is changed | The blocking tests fail; the run stops in CI | "A bad AI answer cannot get through: the tests decide." |
| `fallback` | OpenAI was not reachable (key, quota or network) | The blocking tests fail; the run stops in CI, exactly like Story 1 | "Fail-safe: without AI, this is the traditional pipeline." |
| `idle` | The first test run passed | No fix was needed | Check that `ref` was `demo/build-failure` |

In every case except `applied`, the remaining steps of this runbook do not happen. Skip to the
wrap-up (step 14) and the reset.

---

## Step 7. The blocking test run passes with the AI fix (1 min)

**Explanation.** This is the deterministic proof: the full test suite with the 80% coverage
gate, unchanged, on the patched source. The AI did not decide that the fix is good. The tests
did.

**What to do.** Open **Unit and Integration Tests with Coverage Gate** and its JUnit report (**Tests** tab).

**Expected results and verification.**

- All tests pass (70 passed), including the two that failed in step 5.
- Coverage is reported and is above 80%.

---

## Step 8. Security scans and the AI release-risk review (2 min)

**Explanation.** The scanners run as in Story 1, and the AI adds a bounded security review. AI
findings can only add blockers, never remove one. Then the AI rates the release risk. Its JSON
is the input of the auto-approval policy later, and it records that **an autofix is in the
workspace**.

**What to do.**

1. Show that the parallel scanners and **AI Security Review bounded** finished.
2. Open **AI Release Risk Review** and show the printed JSON.

**Expected results and verification.**

- The scanners report no high findings in the code, so the publish gate will pass.
- The release-risk JSON contains `"files": ["app/pricing.py"]` and `"autofix_applied": true`.
- Its `ai` section has `"source": "llm"`, a `risk` (often `medium` or `high` for a pricing
  change), a `confidence` and a one-sentence `reason`.

---

## Step 9. The image is built with the fix that passed the tests (3 min)

**Explanation.** The build stage starts from a fresh clone of the branch, and that clone still
has the bug. So the pipeline re-applies exactly the patch that passed the blocking tests, and
only then builds. The image you deploy is the code you tested.

**What to do.**

1. **OPA Publish Gate**: it passes.
2. In **CI Build Push and Image Scan**, open **Apply AI Autofix from the test stage**.
3. Then show the build step log and the Trivy step. **OPA Image Gate** passes.

**Expected results and verification.**

- The autofix step log shows `Applied the autofix that passed the blocking test run:` and a
  diff stat for `app/pricing.py`.
- The image `ghcr.io/shemreader/ecommerce-api:story2-<run number>` is pushed. The verified run
  used the older numeric tag `8`.
- Both gates pass.

---

## Step 10. Blue-green staging (2 min)

**Explanation.** As in Story 1: deploy the stage color, smoke-test it before any traffic
moves, swap, then test and profile the live service.

**What to do.** After the swap step:

```bash
kubectl -n ecommerce-staging get svc -o 'custom-columns=SERVICE:.metadata.name,LIVE_COLOR:.spec.selector.harness\.io/color'
kubectl -n ecommerce-staging get deploy -o 'custom-columns=DEPLOYMENT:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'
```

**Expected results and verification.**

- The live color has switched, and runs the new tag.
- Both smoke steps pass.

---

## Step 11. The policy says a human must approve (3 min)

**Explanation.** This is the moment of the story. The release gate passes: the release is
**allowed**. Next, the auto-approval policy decides whether the AI's opinion is enough to skip
a human. It is not, because the image contains a fix that no human has reviewed and that is
not in Git. That is a fixed rule in the policy, not something the AI chooses. The approver sees
the AI's risk rating, its reason and the autofix status in the approval message.

**What to do.**

1. **OPA Release Gate**: it passes. Show its input.
2. **OPA Auto Approval Policy on the AI risk review**: it is red. Show the deny messages.
3. **Approve Production Simulation Deploy**: read the approval message aloud, then click **Approve**.

**Expected results and verification.**

- The auto-approval policy denies with at least
  **`the image contains an AI autofix that is not in Git yet: a human must approve`**.
  The verified run logged:

  ```text
  POLICY: "ecommerce_auto_approval", STATUS: "error", DETAILS: "the image contains an AI autofix that is not in Git yet: a human must approve"
  Policy step failed
  ```

- If the AI rated the change high, it also denies with `AI rated the change high risk: ...`.
- The step failure is **ignored by design**. That is why the final run status is
  **IgnoreFailed** and not Success.
- The approval message reads:
  - `Human approval needed: the OPA auto-approval policy did not allow an automatic promotion`
  - `AI release risk: <risk> (confidence <n>, source llm): <reason>`
  - `AI autofix: applied.`

---

## Step 12. Canary with the AI verdict inside hard limits (3 min)

**Explanation.** The pipeline measures the stable version, deploys a 50% canary and measures
again. The AI compares the two per endpoint and recommends promote or roll back. The **OPA Canary
Gate** uses that verdict only inside hard limits the AI cannot override:
- at least 50 requests
- error rate at most 5%
- p95 latency at most 3 times the baseline

Without a live AI verdict, the fixed thresholds of Story 1 apply.

**What to do.**

1. Show **Baseline Probe**, **Canary Deploy 50 percent** and **Canary Traffic Probe**.
2. Open **AI Canary Analysis and Evidence with hard rails** and show `AI_VERDICT`,
   `AI_VERDICT_CONFIDENCE` and `AI_VERDICT_REASON`.
3. Open **OPA Canary Gate** and show its input (`mode: ai` and the `ai` section) and the result.

**Expected results and verification.**

- `AI_VERDICT=promote` and the canary gate passes. Then the full rolling deploy runs and the
  production-sim smoke test passes.
- If the AI says `rollback` or `inconclusive`, the gate denies with `AI canary verdict is ...`
  and the stage rolls back automatically. That is the designed behaviour: show the rollback
  steps, and say that the AI can stop a release but cannot push one past the limits.

---

## Step 13. Prove the fix is live, and close the loop in Git (3 min)

**Explanation.** Production-sim now runs the corrected discount, although the developer's
commit still has the bug. That gap is exactly why the policy demanded a human. In a real team the
next action is a pull request with the AI's patch, so Git matches what runs.

**What to do.**

1. Check the live behaviour through the port-forward. Restart it if the pods were replaced:

   ```bash
   curl -s -X POST localhost:8080/api/cart/quote \
     -H 'content-type: application/json' \
     -d '{"items":[{"sku":"TSHIRT-BLK-M","quantity":4}]}' | python3 -m json.tool | grep -E 'discount_cents|total_cents'
   kubectl -n ecommerce-production-sim get deploy -o 'custom-columns=DEPLOYMENT:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'
   ```

2. Optional: commit the same fix and open a **draft** pull request. Do not merge it; the reset
   closes it.

   ```bash
   cd "$REPO"
   git checkout demo/build-failure
   sed -i 's/if subtotal_cents > BULK_THRESHOLD_CENTS:/if subtotal_cents >= BULK_THRESHOLD_CENTS:/' app/pricing.py
   git --no-pager diff
   .venv/bin/pytest -q | tail -1
   git commit -am "fix: apply bulk discount at exactly the threshold (from the AI autofix)"
   git push
   gh pr create --draft --base main --head demo/build-failure \
     --title "Demo: AI autofix for the bulk discount threshold" \
     --body "Patch proposed by the AI Autofix step and verified by the blocking test run. Demo only: do not merge."
   ```

**Expected results and verification.**

- The quote returns `"discount_cents": 500` and `"total_cents": 9500`, the same as in step 1.
- Production-sim runs the new tag.
- If you ran the optional part:
  - the diff shows `>` back to `>=`
  - pytest shows `70 passed`
  - `gh` prints the URL of the draft pull request

---

## Step 14. Wrap up: what the AI did and did not do (2 min)

**Explanation.** Summarise with the execution open:

- **The AI did:**
  - diagnosed the failure and wrote the patch
  - rated the release risk
  - judged the canary
- **The AI did not:**
  - decide that the patch was correct: the tests did
  - approve the release: the policy required a human, and a human approved
  - override the canary limits
- **Everything is in the execution:**
  - every AI answer and every policy input and result
  - the approval and the approver

**What to do.** Open **Executions**, then this run. Click through the AI steps, the three policy
steps and the approval.

**Expected results and verification.** The customer can trace each decision to a test, a policy
or a person.

---

## Full reset (after the session, about 3 minutes)

The goal: the next customer starts from exactly the state checked in step 0.

1. **Harness**: in **Executions**, make sure no Story 2 run is **Running** or **Waiting**. Abort any that is.
2. **Port-forward**: stop it with `Ctrl+C` in the second terminal.
3. **Git and GitHub**. The branch is deleted explicitly, because it may contain the fix commit
   from step 13 and `scripts/reset-scenario.sh` keeps such branches.
   - If you opened the draft pull request:

     ```bash
     cd "$REPO"
     gh pr close demo/build-failure --comment "Demo finished." || true
     ```

   - In every case:

     ```bash
     cd "$REPO"
     git status --short                             # commit or stash anything listed here first
     git checkout main
     git pull --ff-only origin main
     git push origin --delete demo/build-failure
     git branch -D demo/build-failure
     scripts/reset-scenario.sh
     git fetch --prune origin
     git branch -a                                  # expect: only main and remotes/origin/main
     git ls-remote --heads origin 'demo/*'          # expect: no output
     gh pr list --state open                        # expect: no demo pull request
     ```

4. **Cluster**: staging and production-sim run the image with the AI fix. Its code matches
   `main`, because the fix restores the `main` line.
   - To check it:

     ```bash
     kubectl -n ecommerce-production-sim get deploy -o 'custom-columns=DEPLOYMENT:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'
     ```

   - Optional: for a build of `main` exactly, run Story 1 (or Story 2) with `ref` = `main` and
     approve it (about 10 minutes).
5. Run the checks of **step 0** again. The environment is ready for the next customer.

## Known issues

- Images are tagged `story2-<run>` (this pipeline) and `story1-<run>` (Story 1), so the two
  pipelines never push the same tag. Runs before 2026-12-09 used the bare run number.
- The auto-approval path without a human (a low-risk change on a branch) is a separate story.
  It is not covered here. On `main` it never applies when the last commit touched `.harness/`.

# Story 1 runbook: Policy as Code stops a vulnerable change before it ships

Pipeline: **Ecommerce Story 1 - Traditional with Policy as Code** (`ecommerce_story1`, project `shemer_test`)
Scenario: `security-finding`
Length: about 35 minutes in front of the customer, plus 10 minutes of preparation.

## The story in one paragraph

A developer adds a helper that runs a shell command built from user input, a classic
command-injection pattern. Tests pass and the code works, so nothing a human would notice in a
quick review stops it. The pipeline's security scanners find it, and a versioned, testable OPA
policy refuses to let the image be built. There is no exception button and no manual override.
The developer fixes the code, runs the same pipeline again, and the release goes all the way to
production-sim: blue-green in staging, a release gate, a human approval and a canary with fixed
thresholds. Every decision is in the audit trail.

**Key message:** every release decision is code: written down, versioned, tested and auditable.

## Verification status

- Rehearsed locally on 2026-12-09:
  - The scenario patch passes lint and tests (coverage 95.71%).
  - Bandit reports `B602 HIGH` and `B404 LOW` in `app/demo_ops.py`.
  - The fix in step 7 passes ruff, Bandit and the tests (coverage 95.12%).
- **Verified in Harness on 2026-12-09, with this runbook's commands:**
  - Run 1 (`fCYrBnDaRq28of0zWoWSjQ`): stopped at the OPA Publish Gate after 2m 28s, status **Aborted**.
  - Run 2 (`8hPQGAPjSVG5wAyLM8FiGQ`): **Success** in 8m 54s. Approved, then canary and full
    rollout. Production-sim served the new tag, and the quote returned 9500.
  - The reset left only `main`, locally and on GitHub.
  - Run 4 (`acPit1u2Q_-QlkuvNNQqqA`, clean `main`): **Success** with the new tag `story1-4`;
    the release gate accepted it.

## Timing

| Run | Where it stops | Duration |
|---|---|---|
| Run 1 (vulnerable code) | OPA Publish Gate | 2m 28s |
| Run 2 (fixed code) | Done: production-sim | 8m 54s, plus the approval |

Stage times from run 2:

| Stage | Time |
|---|---|
| CI | 2m 12s |
| Each OPA gate | 5s |
| Build, push and scan | 2m 37s |
| Staging | 1m 28s |
| Approval stage (without the wait) | 13s |
| Production-sim | 2m 8s |

---

## Step 0. Before the session (not in front of the customer)

**Explanation.** Start from a clean, known state, so the run you show is the one in this
runbook and nothing left over from the last customer.

**What to do.**

```bash
REPO=~/gitprojects/harness/demo/harness-ecommerce-delivery-demo
cd "$REPO"

git checkout main
git pull --ff-only origin main
git status --short                       # expect: no output
git branch -a                            # expect: only main and remotes/origin/main
git ls-remote --heads origin 'demo/*'    # expect: no output (no leftover demo branches)

[ -x .venv/bin/python ] || scripts/local-setup.sh
scripts/verify-demo.sh                   # expect: "Summary: 4 passed, 0 failed, 2 skipped."

kubectl get ns ecommerce-staging ecommerce-production-sim
kubectl -n ecommerce-staging get svc -o 'custom-columns=SERVICE:.metadata.name,LIVE_COLOR:.spec.selector.harness\.io/color'
kubectl -n ecommerce-production-sim get deploy -o 'custom-columns=DEPLOYMENT:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'
```

In Harness (project `shemer_test`):

1. **Account Settings > Delegates**: `shemer-delegate` is **Connected**. The pipelines run on it.
2. **Project Settings > Connectors**: test `k8s_cluster`, `shemer_github_account` and
   `ahemer_ghcr`. All three should pass.
3. **Pipelines > Ecommerce Story 1 > Executions**: no run is **Running** or **Waiting**. Abort any that are.
4. Open two browser tabs: the Story 1 pipeline in Pipeline Studio, and
   **Project Settings > Policies**.

**Expected results and verification.**

- `git status` and `git ls-remote` print nothing.
- `verify-demo.sh` shows `0 failed`.
- Both namespaces exist.
- Staging has one service named `ecommerce-api` (live) and one named `ecommerce-api-stage`.
- Production-sim has `ecommerce-api` with 2 ready replicas.
- The three connectors pass.

---

## Step 1. Introduce the application and the live release (2 min)

**Explanation.** `ecommerce-api` is a small checkout API (products, cart quote, checkout)
deployed with one Helm chart to two namespaces: `ecommerce-staging` (blue-green) and
`ecommerce-production-sim` (canary). Show that it works today, before anything changes.

**What to do.** In a second terminal, keep a port-forward to production-sim open:

```bash
kubectl -n ecommerce-production-sim port-forward svc/ecommerce-api 8080:80
```

In the first terminal:

```bash
curl -s localhost:8080/health
curl -s -X POST localhost:8080/api/cart/quote \
  -H 'content-type: application/json' \
  -d '{"items":[{"sku":"TSHIRT-BLK-M","quantity":4}]}' | python3 -m json.tool
```

**Expected results and verification.**

- `/health` returns `{"status":"ok"}`.
- The quote for four T-shirts ($100.00) returns `"discount_cents": 500`,
  `"total_cents": 9500` and the reason `bulk (5% off orders of $100.00 or more)`.

---

## Step 2. Show the pipeline and the rules (3 min)

**Explanation.** One pipeline, four automated gates and one human approval. The gates are
not settings in a UI: they are Rego policies stored in Git next to the code. A missing piece of
evidence is a deny, so nothing passes by default.

**What to do.**

1. In Pipeline Studio, walk left to right through the stages:
   1. **CI**: lint, tests with an 80% coverage gate, Helm chart check, and four scanners in
      parallel (Semgrep, Gitleaks, Bandit, OSV).
   2. **OPA Publish Gate**.
   3. **Build, push and scan**: the image, then Trivy and an SBOM.
   4. **OPA Image Gate**.
   5. **Staging**: blue-green.
   6. **Release gate and human approval**.
   7. **Production-sim**: canary, then the canary gate.
2. Open **Project Settings > Policies**, then the policy `ecommerce_security_gate`. Read out
   these rules:
   - Code scanners (Semgrep, Bandit): any critical or high finding blocks.
   - Gitleaks: any secret blocks, whatever its severity.
   - OSV and Trivy: a fixable critical blocks; high is a warning.
   - A scanner that did not report blocks.
3. Optional: show the source of the policy and its unit tests in Git:

   ```bash
   cd "$REPO"
   sed -n '1,20p' .harness/policies/security_gate.rego
   ls .harness/policies/tests/
   ```

**Expected results and verification.** The customer sees the seven stages and the policy
text. Stress that changing a rule is a Git commit with review and history.

---

## Step 3. A developer pushes risky code (2 min)

**Explanation.** A developer adds a small report helper. It works, and the tests still pass.
But it builds a shell command from its input (`shell=True`): command injection.

**What to do.**

```bash
cd "$REPO"
scripts/apply-scenario.sh security-finding
git --no-pager show HEAD -- app/demo_ops.py
git push -u origin demo/security-finding
```

**Expected results and verification.**

- The script prints `Applied security-finding on branch demo/security-finding` and one new
  file, `app/demo_ops.py`.
- The diff shows `subprocess.run(f"cat reports/{report_name}.txt", shell=True, ...)`.
- `git push` creates the remote branch `demo/security-finding`.

---

## Step 4. Run the pipeline on the developer's branch (1 min)

**Explanation.** The same pipeline runs for every branch. Nothing is configured specially
for this change.

**What to do.**

1. In Harness: **Pipelines > Ecommerce Story 1 - Traditional with Policy as Code > Run**.
2. Leave the pipeline's own Git branch as `main`. The pipeline YAML is read from `main`.
3. Set the pipeline variables:
   - `ref`: `demo/security-finding`
   - `change_freeze`: `false`
4. Click **Run Pipeline**.

**Expected results and verification.** A new execution starts and the stage
**CI Test Lint Chart and Scan** is running. The execution header shows branch
`demo/security-finding`.

---

## Step 5. CI passes, and the scanners find the problem (3 min)

**Explanation.** Functional quality is fine: lint, tests and the chart check pass. Security
is not. The scanners run in parallel, and their results are only evidence. They do not
decide anything yet.

**What to do.**

1. Open **Unit and Integration Tests with Coverage Gate** and show the log: all tests pass and
   the coverage is above 80%.
2. After the parallel scans finish, open the **Security Tests** tab of the execution and
   filter on Bandit.
3. Open **Collect Security Evidence publish gate**. Its log contains the JSON that goes to
   the policy.

**Expected results and verification.**

- Lint passes, the tests pass (70 passed, coverage about 95.7%), and the chart check passes.
- Bandit reports B602 (`subprocess call with shell=True`) in `app/demo_ops.py`. Locally
  Bandit rates it high. STO counts it as **critical**.
- Semgrep reports **2 high** findings on the same code.
- In the evidence JSON, `scanners.bandit` has `"critical": 1` and `scanners.semgrep` has `"high": 2`.

---

## Step 6. The OPA Publish Gate stops the release (3 min)

**Explanation.** This is the moment of the story. The policy evaluates the evidence and
denies. The pipeline stops **before an image exists**, so there is nothing to deploy, pull
or forget to clean up later. Nobody can click past this gate; changing the outcome means
changing the code or the policy, and both are reviewed commits.

**What to do.**

1. Open stage **OPA Publish Gate**, then step
   **OPA Publish Gate no high findings before the image is pushed**.
2. Show the policy evaluation: the policy set `ecommerce_security_gate`, the input payload
   and the deny message.
3. Show that the later stages (Build, Image Gate, Staging, Approval and Production-sim) did
   not run.
4. Show that production-sim did not change:

   ```bash
   kubectl -n ecommerce-production-sim get deploy -o 'custom-columns=DEPLOYMENT:.metadata.name,IMAGE:.spec.template.spec.containers[0].image'
   ```

**Expected results and verification.**

- The policy step fails with:
  - **`The following Policy Set was not adhered to: ecommerce security gate`**
  - the deny details
    **`bandit found 1 critical and 0 high issues: fix them before release, semgrep found 0 critical and 2 high issues: fix them before release`**
- The execution status is **Aborted**, not Failed: the gate stage's failure strategy is Abort.
- **CI Build Push and Image Scan** never started, so no image was pushed.
- Production-sim still runs the same image tag as in step 0.

---

## Step 7. The developer fixes the code (3 min)

**Explanation.** The fix is ordinary engineering: read the file directly instead of starting
a shell, and keep only the file name so the input cannot leave the reports directory. The
developer can run the same scanner locally before pushing.

**What to do.** Replace the file with the fixed version, check it locally, commit and push:

```bash
cd "$REPO"
git checkout demo/security-finding

cat > app/demo_ops.py <<'EOF'
"""Demo-only maintenance helper for the STO security scenario.

Not routed by the API and never imported by the application. Reads a report file directly
instead of starting a shell, so no external input reaches a command line.
"""

from pathlib import Path

REPORTS_DIR = Path("reports")


def run_report(report_name: str) -> str:
    # Keep only the file name so input cannot leave the reports directory.
    path = REPORTS_DIR / f"{Path(report_name).name}.txt"
    return path.read_text() if path.is_file() else ""
EOF

.venv/bin/ruff check app && .venv/bin/ruff format --check app
.venv/bin/bandit -q -r app && echo "bandit: no findings"
.venv/bin/pytest -q --cov=app | tail -2

git add app/demo_ops.py
git commit -m "fix: read demo reports without a shell"
git push
```

**Expected results and verification.**

- ruff: `All checks passed!` and `7 files already formatted`.
- Bandit prints nothing, then `bandit: no findings`.
- pytest: `70 passed` and `Total coverage: 95.12%`.
- `git push` updates `demo/security-finding` on GitHub.

---

## Step 8. Run again: the gates pass, and the image is built and scanned (6 min)

**Explanation.** Same pipeline, same policies, new evidence, new decision. Only now is an
image built. It is scanned again by Trivy, and the **OPA Image Gate** checks it before any
deployment. The image tag is `story1-<run number>`: unique per run, never moved.

**What to do.**

1. Run the pipeline again with the same inputs: `ref` = `demo/security-finding`,
   `change_freeze` = `false`.
2. While CI runs (about 2 minutes), show that the Security Tests tab no longer contains the
   B602 finding or the Semgrep findings.
3. Open the **OPA Publish Gate** evaluation: it passes.
4. In **CI Build Push and Image Scan**:
   1. Show the build step log with the pushed tag.
   2. Show the Trivy step: the table of critical and high CVEs, and the SBOM
      `reports/sbom.cdx.json`.
5. Open the **OPA Image Gate** evaluation: it passes. It may show warnings for high CVEs
   (tracked, not blocking).

**Expected results and verification.**

- The publish gate and the image gate pass.
- The build log shows `ghcr.io/shemreader/ecommerce-api:story1-<run number>`, tagged with the commit SHA too.
- Staging starts automatically.

---

## Step 9. Blue-green deployment to staging (2 min)

**Explanation.** The new version is deployed next to the live one in the "stage" color and
smoke-tested **before** any traffic moves. Then the services swap, and the live service is
tested again and profiled. If anything fails, the stage rolls back by swapping back.

**What to do.**

1. Show the steps: **Blue Green Deploy**, **Smoke Test stage service before the swap**,
   **Swap primary and stage services**, **Smoke Test and Traffic Probe primary service**.
2. In the terminal, after the swap step:

   ```bash
   kubectl -n ecommerce-staging get svc -o 'custom-columns=SERVICE:.metadata.name,LIVE_COLOR:.spec.selector.harness\.io/color'
   kubectl -n ecommerce-staging get deploy -o 'custom-columns=DEPLOYMENT:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'
   ```

**Expected results and verification.**

- The live color of `ecommerce-api` is now the other color than in step 0.
- The deployment of that color runs the new image tag.
- Both smoke steps pass. **Collect Release Evidence** writes the release evidence JSON.

---

## Step 10. Release gate and human approval (2 min)

**Explanation.** Before production-sim, a second policy checks the whole release:
- the namespace and environment pair is allowed
- the image tag is immutable
- the tests passed with coverage of at least 80%
- the chart is valid
- the staging smoke tests passed
- both security gates passed
- no change freeze is active

In Story 1 a human **always** approves after that: the approver sees the evidence and does
not have to trust a status light.

**What to do.**

1. Open **OPA Release Gate** and show the input JSON (tests, coverage, staging, security,
   freeze) and the result.
2. Open **Approve Production Simulation Deploy**. Read the approval message: build number,
   commit, the gates that passed and the coverage.
3. Click **Approve**.

**Expected results and verification.**

- The release gate passes.
- The approval step waits for a member of `_project_all_users`, and after the approval the
  production-sim stage starts.

Optional variant (add 4 minutes): run the pipeline once with `change_freeze` = `true`. The
release gate then denies with **`a change freeze is active: production-sim deploys are blocked`**.

---

## Step 11. Canary to production-sim and the canary gate (3 min)

**Explanation.** The pipeline first measures the stable version (the baseline). It then sends
half of the pods to the new version and measures again. The **OPA Canary Gate** compares the
two with fixed thresholds:
- error rate at most 1%
- p95 latency at most 1.5 times the baseline (plus 20 ms)
- hard limits: at least 50 requests, error rate at most 5%, p95 at most 3 times the baseline

If the gate denies, the stage rolls back automatically.

**What to do.**

1. Show **Baseline Probe**, **Canary Deploy 50 percent** and **Canary Traffic Probe**.
2. While the canary runs:

   ```bash
   kubectl -n ecommerce-production-sim get deploy -o 'custom-columns=DEPLOYMENT:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'
   ```

3. Open **OPA Canary Gate** and show the input: `mode: traditional`, the baseline and canary
   request counts, the error rates and the p95 values.
4. After **Full Rolling Deploy** and **Smoke Test Production Sim**, check the release through
   the port-forward from step 1. If the pods were replaced, restart the port-forward.

   ```bash
   curl -s localhost:8080/health
   curl -s -X POST localhost:8080/api/cart/quote \
     -H 'content-type: application/json' \
     -d '{"items":[{"sku":"TSHIRT-BLK-M","quantity":4}]}' | python3 -m json.tool | grep -E 'discount_cents|total_cents'
   kubectl -n ecommerce-production-sim get deploy -o 'custom-columns=DEPLOYMENT:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'
   ```

**Expected results and verification.**

- During the canary, a canary deployment runs the new tag next to the stable one.
- The canary gate passes.
- After the rollout, `ecommerce-api` runs the new tag, with all pods ready.
- `/health` returns `ok`, and the quote still returns `"discount_cents": 500` and `"total_cents": 9500`.
- The execution status is **Success**.

---

## Step 12. Wrap up: the audit trail (2 min)

**Explanation.** Both runs are kept: the denied one and the approved one. For each, Harness
stores:
- which policy version ran
- its input and its result
- the scanner results
- who approved, and when

That is the answer to an auditor's question "why did this go to production?"

**What to do.** Open the pipeline's **Executions** list. Show the failed run 1 and its deny,
then the successful run 2, its approval and its gates.

**Expected results and verification.** Both executions are listed, with their policy
evaluations and the approver's name on run 2.

---

## Full reset (after the session, about 3 minutes)

The goal: the next customer starts from exactly the state checked in step 0.

1. **Harness**: in **Executions**, make sure no Story 1 run is **Running** or **Waiting**.
   Abort any that is.
2. **Port-forward**: stop it with `Ctrl+C` in the second terminal.
3. **Git** (local and GitHub). `scripts/reset-scenario.sh` keeps a branch that contains more
   than the seeded commit, and this branch contains the fix from step 7. So the demo branch is
   deleted explicitly. The delete steps run only if the branch still exists, so the block works
   whether or not an earlier cleanup already removed it:

   ```bash
   cd "$REPO"
   git status --short                             # commit or stash anything listed here first
   git checkout main
   git pull --ff-only origin main
   git show-ref --verify --quiet refs/heads/demo/security-finding && git branch -D demo/security-finding
   git ls-remote --exit-code --heads origin demo/security-finding >/dev/null && git push origin --delete demo/security-finding
   scripts/reset-scenario.sh
   git fetch --prune origin
   git branch -a                                  # expect: only main and remotes/origin/main, plus any open fix branch
   git ls-remote --heads origin 'demo/*'          # expect: no output, unless a fix branch is still open
   ```

   A fix branch such as `demo/story1-v1-semgrep-fp` is not removed by the script. Delete it
   only after it is merged: `git branch -d <name>` locally (git refuses unless it is merged) and
   `git push origin --delete <name>` on GitHub.

4. **Cluster**: staging and production-sim now run the build from the fixed branch.
   - It behaves like `main`: `app/demo_ops.py` is never imported by the application.
   - To check it:

     ```bash
     kubectl -n ecommerce-production-sim get deploy -o 'custom-columns=DEPLOYMENT:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'
     kubectl -n ecommerce-staging get svc -o 'custom-columns=SERVICE:.metadata.name,LIVE_COLOR:.spec.selector.harness\.io/color'
     ```

   - Optional: for a build of `main` exactly, run Story 1 with `ref` = `main` and approve it
     (about 10 minutes).
5. Run the checks of **step 0** again. The environment is ready for the next customer.

## Notes

- Images are tagged `story1-<run>` (this pipeline) and `story2-<run>` (Story 2), so the two
  pipelines never push the same tag. Until 2026-12-09 both used the bare run number and could
  overwrite each other's tag: older images in GHCR and older runs still show numeric tags.

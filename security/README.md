# Security scanning for the demo

## What is scanned

- Harness STO runs Semgrep Code against the repository with the custom rules in
  `semgrep-demo-rules.yml`. The findings are stored in STO for each run.
- `make security-local` runs the same rules locally when Semgrep is installed, and
  writes SARIF 2.1.0 to `semgrep.sarif`. Use this for a preview only. The STO gate is
  the authoritative check.

## The gate

The STO scan fails the pipeline on `high` severity or higher. The demo rule is
`ERROR` severity and maps to high. The gate runs before `Build_and_Push` and before any
deployment stage.

## Rule intent

`demo-python-subprocess-shell-true` flags `subprocess` calls that use `shell=True`.
The clean `main` branch has no such call, so the rule reports nothing on the
baseline. Only the `demo/security-finding` scenario adds one, in `app/demo_ops.py`.

The seeded code is not reachable from the API and is never executed. It contains no
real credentials, endpoints or exploit payload.

## Constraints

- Do not suppress, relax or delete this rule to make a gate pass.
- Do not add `# nosemgrep` comments to the application code.
- The fix for Scenario B is to remove the unsafe call, not to change the gate.

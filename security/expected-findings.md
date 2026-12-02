# Expected STO findings

| Run | Branch | Expected STO result | Gate |
|---|---|---|---|
| Clean baseline | `main` | 0 findings from `demo-python-subprocess-shell-true` | PASS |
| Security scenario | `demo/security-finding` | 1 finding: `demo-python-subprocess-shell-true`, severity ERROR (high), file `app/demo_ops.py`, the `subprocess.run` line | FAIL (blocks publish and deploy) |
| After remediation | `demo/security-finding` with the unsafe call removed | 0 findings | PASS |

Record the actual STO execution ID, finding ID and scanner name in
`docs/IMPLEMENTATION-REPORT.md` after the real run. Do not copy values from this file
as evidence.

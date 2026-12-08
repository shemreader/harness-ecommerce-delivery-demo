# Policies (OPA Policy as Code)

Four custom policies, evaluated by Harness Policy steps in the two demo pipelines. Each Policy
step sends a JSON payload built by `scripts/evidence.py` (or, for auto-approval, by
`scripts/ai/ai_decision.py change-risk`). The input shape is documented at the top of each file.

| Policy | Where it runs | Decides |
|---|---|---|
| `security_gate.rego` | CI, before the push (publish gate) and before any deploy (image gate) | Scanner findings. Code scanners and secrets: high and above block. Dependency and image CVEs: fixable critical blocks, high warns. A scanner that did not report blocks. |
| `release_gate.rego` | Approval stage, before production-sim | Target namespace and environment, immutable tag, tests, 80% coverage, chart check, staging smoke tests, both security gates, change freeze. |
| `auto_approval.rego` | Approval stage, story 2 only | Whether the AI risk review is enough to skip the human approval. Low risk, confidence 0.7 or more, a live AI verdict, at most 80 changed lines, no protected paths, no AI autofix in the image. A deny means "ask a human", not "stop". |
| `canary_gate.rego` | Production-sim canary | Promote or roll back. Hard rails (5% errors, 3x p95 latency, 50 requests) in both stories. Story 1 adds fixed thresholds. Story 2 uses the AI verdict inside the rails, and the fixed thresholds when the AI is unavailable. |

Harness objects to create: `policy-sets.yaml`.

## Rules for these files

- Missing evidence must deny. Use positive helper rules (`not coverage_ok`), never
  `not input.x >= y`: OPA treats a negated comparison on a missing field as undefined, which
  fails open. The tests cover the empty-input case for every policy.
- The AI can add strictness, never remove it. No policy lets an AI field lower a hard rule.
- Classic Rego syntax (`deny[msg] { ... }`), tested with OPA 0.70.

## Tests

```bash
docker run --rm -v "$PWD/.harness/policies:/p" openpolicyagent/opa:0.70.0 test /p -v
docker run --rm -v "$PWD/.harness/policies:/p" openpolicyagent/opa:0.70.0 check --strict /p
```

Last run: 42 of 42 tests pass, strict check clean.

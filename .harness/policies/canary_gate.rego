# Policy: ecommerce_canary_gate  (Custom, evaluated after the production-sim canary)
#
# Input (built by the step "canary_evidence"):
#   {
#     "mode": "traditional" | "ai",
#     "baseline": {"requests": n, "error_rate": f, "p95_ms": f},   # stable version, before canary
#     "canary":   {"requests": n, "error_rate": f, "p95_ms": f},   # stable + canary pods
#     "ai": {"verdict": "promote|rollback|inconclusive", "confidence": f, "source": "llm|fallback",
#            "reason": "..."}                                       # mode ai only
#   }
#
# Hard safety rails apply in both modes and the AI cannot override them.
# Traditional mode adds fixed, tight thresholds.
# AI mode uses the AI verdict inside the rails. If the AI is unavailable it falls back to the
# traditional thresholds.
package ecommerce.canary_gate

min_requests := 50

rail_error_rate := 0.05

rail_latency_factor := 3

rail_latency_floor_ms := 300

fixed_error_rate := 0.01

fixed_latency_factor := 1.5

fixed_latency_slack_ms := 20

deny[msg] {
	not enough_requests
	msg := sprintf("only %v canary requests: at least %v are needed", [object.get(input, ["canary", "requests"], 0), min_requests])
}

deny[msg] {
	field := ["error_rate", "p95_ms"][_]
	not has_number("canary", field)
	msg := sprintf("canary %v is missing", [field])
}

deny[msg] {
	not has_number("baseline", "p95_ms")
	msg := "baseline p95_ms is missing"
}

deny[msg] {
	input.canary.error_rate > rail_error_rate
	msg := sprintf("canary error rate %v is above the hard rail %v", [input.canary.error_rate, rail_error_rate])
}

deny[msg] {
	input.canary.p95_ms > rail_latency_floor_ms
	input.canary.p95_ms > rail_latency_factor * input.baseline.p95_ms
	msg := sprintf("canary p95 %vms is over %vx the baseline %vms", [input.canary.p95_ms, rail_latency_factor, input.baseline.p95_ms])
}

deny[msg] {
	use_fixed_thresholds
	input.canary.error_rate > fixed_error_rate
	msg := sprintf("canary error rate %v is above the fixed threshold %v", [input.canary.error_rate, fixed_error_rate])
}

deny[msg] {
	use_fixed_thresholds
	input.canary.p95_ms > fixed_latency_factor * input.baseline.p95_ms
	input.canary.p95_ms - input.baseline.p95_ms > fixed_latency_slack_ms
	msg := sprintf("canary p95 %vms is over %vx the baseline %vms", [input.canary.p95_ms, fixed_latency_factor, input.baseline.p95_ms])
}

deny[msg] {
	ai_verdict_in_use
	not input.ai.verdict == "promote"
	msg := sprintf("AI canary verdict is %v: %v", [object.get(input, ["ai", "verdict"], "missing"), object.get(input, ["ai", "reason"], "")])
}

use_fixed_thresholds {
	input.mode == "traditional"
}

use_fixed_thresholds {
	input.mode == "ai"
	not ai_verdict_in_use
}

ai_verdict_in_use {
	input.mode == "ai"
	input.ai.source == "llm"
}

enough_requests {
	is_number(input.canary.requests)
	input.canary.requests >= min_requests
}

has_number(section, field) {
	is_number(input[section][field])
}

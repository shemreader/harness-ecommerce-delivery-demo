package ecommerce.canary_gate

base := {"requests": 200, "error_rate": 0, "p95_ms": 20}

healthy := {"requests": 200, "error_rate": 0, "p95_ms": 22}

test_traditional_healthy_promotes {
	count(deny) == 0 with input as {"mode": "traditional", "baseline": base, "canary": healthy}
}

test_traditional_small_latency_noise_promotes {
	# 35ms vs 20ms is 1.75x but only 15ms slower: inside the fixed slack.
	count(deny) == 0 with input as {"mode": "traditional", "baseline": base, "canary": {"requests": 200, "error_rate": 0, "p95_ms": 35}}
}

test_traditional_two_percent_errors_rolls_back {
	count(deny) == 1 with input as {"mode": "traditional", "baseline": base, "canary": {"requests": 200, "error_rate": 0.02, "p95_ms": 22}}
}

test_ai_promote_inside_rails_promotes {
	# 2% errors breaks the fixed threshold, but the AI judged it acceptable and it is inside the rail.
	inp := {"mode": "ai", "baseline": base, "canary": {"requests": 200, "error_rate": 0.02, "p95_ms": 22}, "ai": {"verdict": "promote", "confidence": 0.8, "source": "llm", "reason": "errors are client 4xx"}}
	count(deny) == 0 with input as inp
}

test_ai_cannot_override_hard_rail {
	inp := {"mode": "ai", "baseline": base, "canary": {"requests": 200, "error_rate": 0.2, "p95_ms": 22}, "ai": {"verdict": "promote", "confidence": 0.99, "source": "llm", "reason": "looks fine"}}
	count(deny) == 1 with input as inp
}

test_ai_rollback_rolls_back {
	inp := {"mode": "ai", "baseline": base, "canary": healthy, "ai": {"verdict": "rollback", "confidence": 0.7, "source": "llm", "reason": "checkout latency trend"}}
	count(deny) == 1 with input as inp
}

test_ai_fallback_uses_fixed_thresholds {
	inp := {"mode": "ai", "baseline": base, "canary": {"requests": 200, "error_rate": 0.02, "p95_ms": 22}, "ai": {"verdict": "inconclusive", "confidence": 0, "source": "fallback", "reason": "LLM unavailable"}}
	count(deny) == 1 with input as inp
}

test_too_few_requests_rolls_back {
	count(deny) == 1 with input as {"mode": "traditional", "baseline": base, "canary": {"requests": 10, "error_rate": 0, "p95_ms": 20}}
}

test_latency_rail {
	inp := {"mode": "ai", "baseline": base, "canary": {"requests": 200, "error_rate": 0, "p95_ms": 900}, "ai": {"verdict": "promote", "confidence": 0.9, "source": "llm", "reason": "x"}}
	count(deny) == 1 with input as inp
}

test_missing_canary_metrics_rolls_back {
	count(deny) >= 3 with input as {"mode": "traditional", "baseline": base, "canary": {}}
}

test_ai_missing_verdict_rolls_back {
	inp := {"mode": "ai", "baseline": base, "canary": healthy, "ai": {"source": "llm", "confidence": 0.9}}
	count(deny) == 1 with input as inp
}

test_unknown_mode_still_has_rails {
	count(deny) == 1 with input as {"mode": "other", "baseline": base, "canary": {"requests": 200, "error_rate": 0.3, "p95_ms": 22}}
}

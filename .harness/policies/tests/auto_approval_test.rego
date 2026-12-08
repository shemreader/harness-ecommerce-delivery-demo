package ecommerce.auto_approval

low_risk := {
	"change": {"files": ["app/pricing.py"], "lines_changed": 12, "autofix_applied": false},
	"ai": {"risk": "low", "confidence": 0.9, "source": "llm", "reason": "small pricing fix"},
}

test_low_risk_is_auto_approved {
	count(deny) == 0 with input as low_risk
}

test_medium_risk_is_auto_approved {
	inp := json.patch(low_risk, [{"op": "replace", "path": "/ai/risk", "value": "medium"}])
	count(deny) == 0 with input as inp
}

test_high_risk_needs_human {
	inp := json.patch(low_risk, [{"op": "replace", "path": "/ai/risk", "value": "high"}])
	count(deny) == 1 with input as inp
}

test_fallback_needs_human {
	inp := json.patch(low_risk, [{"op": "replace", "path": "/ai/source", "value": "fallback"}])
	count(deny) == 1 with input as inp
}

test_low_confidence_needs_human {
	inp := json.patch(low_risk, [{"op": "replace", "path": "/ai/confidence", "value": 0.5}])
	count(deny) == 1 with input as inp
}

test_pipeline_path_needs_human_even_if_ai_says_low {
	inp := json.patch(low_risk, [{"op": "replace", "path": "/change/files", "value": ["app/pricing.py", ".harness/pipelines/story2-ai-integrated.yaml"]}])
	count(deny) == 1 with input as inp
}

test_deploy_path_is_auto_approved {
	inp := json.patch(low_risk, [{"op": "replace", "path": "/change/files", "value": ["app/pricing.py", "deploy/helm/ecommerce-api/values.yaml"]}])
	count(deny) == 0 with input as inp
}

test_big_change_needs_human {
	inp := json.patch(low_risk, [{"op": "replace", "path": "/change/lines_changed", "value": 400}])
	count(deny) == 1 with input as inp
}

test_any_autofix_needs_human {
	inp := json.patch(low_risk, [{"op": "replace", "path": "/change/autofix_applied", "value": true}])
	count(deny) == 1 with input as inp
}

test_missing_ai_risk_needs_human {
	inp := json.remove(low_risk, ["ai/risk"])
	count(deny) == 1 with input as inp
}

test_missing_change_size_needs_human {
	inp := json.remove(low_risk, ["change/lines_changed"])
	count(deny) == 1 with input as inp
}

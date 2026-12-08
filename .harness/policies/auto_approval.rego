# Policy: ecommerce_auto_approval  (Custom, story 2 only)
#
# "AI proposes, policy disposes." The AI change-risk reviewer gives an opinion. This policy
# decides, with fixed rules, whether that opinion is enough to skip the human approval.
# A deny here does NOT stop the pipeline: the Policy step ignores failure, and the human
# approval step runs when this step did not succeed.
#
# This policy runs right after ecommerce_release_gate in the same stage. If the release gate
# denies, the stage stops before this policy runs, so it does not repeat those checks.
#
# Input (the CHANGE_JSON output of the AI change-risk step in the CI stage):
#   {
#     "change": {"files": ["app/pricing.py"], "lines_changed": 12, "autofix_applied": false},
#     "ai": {"risk": "low|medium|high", "confidence": 0.0-1.0, "source": "llm|fallback",
#            "reason": "..."}
#   }
package ecommerce.auto_approval

# Paths that always need a human: the pipelines and the gates themselves. A change here could
# weaken the very checks that judge it, so it is never auto-approved.
protected_prefixes := [
	".harness/",
]

max_lines_for_auto := 300

min_confidence := 0.7

deny[msg] {
	not input.ai.source == "llm"
	msg := "no AI verdict (fallback mode): a human must approve"
}

deny[msg] {
	not risk_ok
	msg := sprintf("AI rated the change %v risk: %v", [object.get(input, ["ai", "risk"], "missing"), object.get(input, ["ai", "reason"], "")])
}

risk_ok {
	input.ai.risk == "low"
}

risk_ok {
	input.ai.risk == "medium"
}

deny[msg] {
	not confidence_ok
	msg := sprintf("AI confidence %v is below %v", [object.get(input, ["ai", "confidence"], "missing"), min_confidence])
}

deny[msg] {
	file := input.change.files[_]
	prefix := protected_prefixes[_]
	startswith(file, prefix)
	msg := sprintf("%v is a protected path: a human must approve", [file])
}

deny[msg] {
	not size_known
	msg := "change size is unknown: a human must approve"
}

deny[msg] {
	input.change.lines_changed > max_lines_for_auto
	msg := sprintf("%v lines changed: more than %v needs a human", [input.change.lines_changed, max_lines_for_auto])
}

deny[msg] {
	input.change.autofix_applied == true
	msg := "the image contains an AI autofix that is not in Git yet: a human must approve"
}

confidence_ok {
	is_number(input.ai.confidence)
	input.ai.confidence >= min_confidence
}

size_known {
	is_number(input.change.lines_changed)
}

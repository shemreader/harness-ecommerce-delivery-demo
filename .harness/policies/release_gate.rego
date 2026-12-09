# Policy: ecommerce_release_gate  (Custom, evaluated by a Policy step before production-sim)
#
# Deterministic release rules. Both stories run this gate. It decides whether a release is
# ALLOWED. It does not decide whether a human must approve: story 1 always asks a human,
# story 2 asks the ecommerce_auto_approval policy.
#
# Input (built by the step "collect_release_evidence"):
#   {
#     "target":   {"namespace": "...", "environment": "..."},
#     "artifact": {"tag": "42", "commit": "<sha>"},
#     "tests":    {"passed": true, "coverage": 98.1},
#     "manifests":{"passed": true},
#     "staging":  {"smoke_passed": true, "stage_smoke_passed": true},
#     "security": {"publish_gate_passed": true, "deploy_gate_passed": true},
#     "freeze":   {"active": false}
#   }
package ecommerce.release_gate

allowed_targets := {
	"ecommerce-staging": "demo_staging",
	"ecommerce-production-sim": "demo_production_sim",
}

min_coverage := 80

deny[msg] {
	not target_ok
	msg := sprintf("namespace %v is not an allowed demo namespace", [object.get(input, ["target", "namespace"], "missing")])
}

deny[msg] {
	expected := allowed_targets[input.target.namespace]
	input.target.environment != expected
	msg := sprintf("environment %v does not match namespace %v (expected %v)", [input.target.environment, input.target.namespace, expected])
}

deny[msg] {
	not tag_ok
	msg := sprintf("image tag %v is not immutable: use story1-<run>, story2-<run>, the pipeline sequence ID or a commit SHA", [object.get(input, ["artifact", "tag"], "missing")])
}

deny[msg] {
	not input.tests.passed == true
	msg := "the blocking test run did not pass"
}

deny[msg] {
	not coverage_ok
	msg := sprintf("coverage %v is below the %v%% gate", [object.get(input, ["tests", "coverage"], "missing"), min_coverage])
}

deny[msg] {
	not input.manifests.passed == true
	msg := "Helm chart validation did not pass"
}

deny[msg] {
	not input.staging.smoke_passed == true
	msg := "staging smoke test did not pass"
}

deny[msg] {
	not input.security.publish_gate_passed == true
	msg := "the publish security gate did not pass"
}

deny[msg] {
	not input.security.deploy_gate_passed == true
	msg := "the deploy (image) security gate did not pass"
}

deny[msg] {
	input.freeze.active == true
	msg := "a change freeze is active: production-sim deploys are blocked"
}

immutable_tag(tag) {
	regex.match(`^[0-9]+$`, tag)
}

immutable_tag(tag) {
	regex.match(`^[0-9a-f]{7,40}$`, tag)
}

# The story pipelines tag images story1-<run> and story2-<run>: unique per run, never moved.
immutable_tag(tag) {
	regex.match(`^story[12]-[0-9]+$`, tag)
}

coverage_ok {
	is_number(input.tests.coverage)
	input.tests.coverage >= min_coverage
}

target_ok {
	allowed_targets[input.target.namespace]
}

tag_ok {
	immutable_tag(input.artifact.tag)
}

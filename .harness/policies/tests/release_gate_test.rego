package ecommerce.release_gate

good := {
	"target": {"namespace": "ecommerce-production-sim", "environment": "demo_production_sim"},
	"artifact": {"tag": "42", "commit": "abc1234"},
	"tests": {"passed": true, "coverage": 98.1},
	"manifests": {"passed": true},
	"staging": {"smoke_passed": true, "stage_smoke_passed": true},
	"security": {"publish_gate_passed": true, "deploy_gate_passed": true},
	"freeze": {"active": false},
}

test_good_release_passes {
	count(deny) == 0 with input as good
}

test_foreign_namespace_blocks {
	inp := json.patch(good, [{"op": "replace", "path": "/target/namespace", "value": "default"}])
	count(deny) > 0 with input as inp
}

test_env_namespace_mismatch_blocks {
	inp := json.patch(good, [{"op": "replace", "path": "/target/environment", "value": "demo_staging"}])
	count(deny) == 1 with input as inp
}

test_latest_tag_blocks {
	inp := json.patch(good, [{"op": "replace", "path": "/artifact/tag", "value": "latest"}])
	count(deny) == 1 with input as inp
}

test_sha_tag_passes {
	inp := json.patch(good, [{"op": "replace", "path": "/artifact/tag", "value": "4455e63"}])
	count(deny) == 0 with input as inp
}

test_story_tag_passes {
	inp := json.patch(good, [{"op": "replace", "path": "/artifact/tag", "value": "story2-8"}])
	count(deny) == 0 with input as inp
}

test_other_prefixed_tag_blocks {
	inp := json.patch(good, [{"op": "replace", "path": "/artifact/tag", "value": "story2-latest"}])
	count(deny) == 1 with input as inp
}

test_low_coverage_blocks {
	inp := json.patch(good, [{"op": "replace", "path": "/tests/coverage", "value": 79.9}])
	count(deny) == 1 with input as inp
}

test_failed_smoke_blocks {
	inp := json.patch(good, [{"op": "replace", "path": "/staging/smoke_passed", "value": false}])
	count(deny) == 1 with input as inp
}

test_freeze_blocks {
	inp := json.patch(good, [{"op": "replace", "path": "/freeze/active", "value": true}])
	count(deny) == 1 with input as inp
}

test_missing_evidence_blocks {
	count(deny) >= 6 with input as {"target": {"namespace": "ecommerce-staging", "environment": "demo_staging"}, "artifact": {"tag": "1"}}
}

test_empty_input_blocks {
	count(deny) >= 8 with input as {}
}

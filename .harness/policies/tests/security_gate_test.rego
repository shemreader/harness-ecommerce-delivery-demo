package ecommerce.security_gate

clean := {"critical": 0, "high": 0, "medium": 0, "low": 0}

publish_clean := {"gate": "publish", "scanners": {"semgrep": clean, "gitleaks": clean, "bandit": clean, "osv": clean}}

test_publish_clean_passes {
	count(deny) == 0 with input as publish_clean
}

test_semgrep_high_blocks {
	inp := json.patch(publish_clean, [{"op": "replace", "path": "/scanners/semgrep/high", "value": 1}])
	count(deny) == 1 with input as inp
}

test_missing_scanner_blocks {
	inp := json.remove(publish_clean, ["scanners/osv"])
	deny["required scanner osv did not report for the publish gate"] with input as inp
}

test_null_count_blocks {
	inp := json.patch(publish_clean, [{"op": "replace", "path": "/scanners/bandit/high", "value": null}])
	count(deny) > 0 with input as inp
}

test_any_secret_blocks {
	inp := json.patch(publish_clean, [{"op": "replace", "path": "/scanners/gitleaks/low", "value": 1}])
	count(deny) == 1 with input as inp
}

test_osv_high_warns_only {
	inp := json.patch(publish_clean, [{"op": "replace", "path": "/scanners/osv/high", "value": 3}])
	count(deny) == 0 with input as inp
	count(warn) == 1 with input as inp
}

test_trivy_critical_blocks_deploy {
	inp := {"gate": "deploy", "scanners": {"trivy": {"critical": 1, "high": 0, "medium": 0, "low": 0}}}
	count(deny) == 1 with input as inp
}

test_ai_security_high_blocks {
	inp := json.patch(publish_clean, [{"op": "add", "path": "/scanners/ai_security", "value": {"critical": 0, "high": 2, "medium": 0, "low": 0}}])
	count(deny) == 1 with input as inp
}

test_unknown_gate_blocks {
	count(deny) > 0 with input as {"gate": "other", "scanners": {}}
}

test_missing_gate_blocks {
	count(deny) > 0 with input as {"scanners": {}}
}

test_missing_severity_key_blocks {
	inp := json.remove(publish_clean, ["scanners/semgrep/high"])
	deny["scanner semgrep has no high count: the scan did not finish"] with input as inp
}

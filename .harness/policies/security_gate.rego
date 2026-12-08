# Policy: ecommerce_security_gate  (Harness policy set type: Custom, evaluated by a Policy step)
#
# Input (built by the pipeline step "collect_security_evidence"):
#   {
#     "gate": "publish" | "deploy",
#     "scanners": {
#       "<name>": {"critical": n, "high": n, "medium": n, "low": n}   # null counts = scanner did not report
#     }
#   }
#
# Rules
#   - Every scanner required for the gate must have reported.
#   - Code scanners we control (semgrep, bandit, ai_security): any critical or high blocks.
#   - Secrets (gitleaks): any finding of any severity blocks.
#   - Dependency and image scanners (osv, trivy): fixable critical blocks, high warns.
#     They read a CVE database that changes daily, so high is tracked, not blocking, to keep
#     the demo deterministic. Trivy runs with --ignore-unfixed, so its counts are fixable only.
#   - Medium findings warn.
package ecommerce.security_gate

required_scanners := {
	"publish": ["semgrep", "gitleaks", "bandit", "osv"],
	"deploy": ["trivy"],
}

code_scanners := {"semgrep", "bandit", "ai_security"}

dependency_scanners := {"osv", "trivy"}

severities := ["critical", "high", "medium", "low"]

deny[msg] {
	not gate_known
	msg := sprintf("unknown gate %v: expected publish or deploy", [object.get(input, "gate", "missing")])
}

deny[msg] {
	name := required_scanners[input.gate][_]
	not input.scanners[name]
	msg := sprintf("required scanner %v did not report for the %v gate", [name, input.gate])
}

deny[msg] {
	name := required_scanners[input.gate][_]
	result := input.scanners[name]
	sev := severities[_]
	not has_count(result, sev)
	msg := sprintf("scanner %v has no %v count: the scan did not finish", [name, sev])
}

deny[msg] {
	result := input.scanners[name]
	code_scanners[name]
	count_of(result, "critical") + count_of(result, "high") > 0
	msg := sprintf("%v found %v critical and %v high issues: fix them before release", [name, count_of(result, "critical"), count_of(result, "high")])
}

deny[msg] {
	result := input.scanners.gitleaks
	total := ((count_of(result, "critical") + count_of(result, "high")) + count_of(result, "medium")) + count_of(result, "low")
	total > 0
	msg := sprintf("gitleaks found %v secret(s): secrets always block", [total])
}

deny[msg] {
	result := input.scanners[name]
	dependency_scanners[name]
	count_of(result, "critical") > 0
	msg := sprintf("%v found %v fixable critical vulnerabilities", [name, count_of(result, "critical")])
}

warn[msg] {
	result := input.scanners[name]
	dependency_scanners[name]
	count_of(result, "high") > 0
	msg := sprintf("%v found %v high vulnerabilities (tracked, not blocking)", [name, count_of(result, "high")])
}

warn[msg] {
	result := input.scanners[name]
	count_of(result, "medium") > 0
	msg := sprintf("%v found %v medium issues", [name, count_of(result, "medium")])
}

count_of(result, sev) = n {
	is_number(result[sev])
	n := result[sev]
}

count_of(result, sev) = 0 {
	not is_number(result[sev])
}

gate_known {
	required_scanners[input.gate]
}

has_count(result, sev) {
	is_number(result[sev])
}

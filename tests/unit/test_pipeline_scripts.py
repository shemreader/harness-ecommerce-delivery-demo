"""Tests for the pipeline helper scripts: AI guardrails, evidence payloads and the probe."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ai = load("ai_decision", "scripts/ai/ai_decision.py")
evidence = load("evidence", "scripts/evidence.py")
probe = load("probe", "scripts/probe.py")


def make_patch(path: str, removed: str = "old", added: str = "new") -> str:
    return (
        f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"
        f"@@ -1 +1 @@\n-{removed}\n+{added}\n"
    )


# ---------------------------------------------------------------- AI guardrails


def test_autofix_allows_app_source():
    assert ai.autofix_violations(make_patch("app/pricing.py")) == []


@pytest.mark.parametrize(
    "path",
    ["tests/unit/test_pricing.py", "pyproject.toml", ".harness/pipelines/x.yaml", "deploy/helm/a"],
)
def test_autofix_rejects_protected_paths(path):
    assert ai.autofix_violations(make_patch(path))


def test_autofix_rejects_huge_patch():
    big = "".join(f"-a{i}\n+b{i}\n" for i in range(ai.MAX_AUTOFIX_LINES))
    patch = "--- a/app/x.py\n+++ b/app/x.py\n@@ -1 +1 @@\n" + big
    assert any("larger" in p for p in ai.autofix_violations(patch))


def test_autofix_rejects_empty_patch():
    assert ai.autofix_violations("not a diff")


PRICING_BUG = "x = 1\nif subtotal > LIMIT:\n    pass\ny = 2\n"


def git_workspace(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "pricing.py").write_text(PRICING_BUG)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_pricing.py").write_text("assert True\n")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    return tmp_path


def fix_edit(**overrides) -> dict:
    return {
        "file": "app/pricing.py",
        "find": "if subtotal > LIMIT:",
        "replace": "if subtotal >= LIMIT:",
    } | overrides


def test_apply_edits_fixes_the_source_and_returns_a_git_diff(tmp_path):
    work = git_workspace(tmp_path)
    status, patch, problems = ai.apply_edits([fix_edit()], cwd=work)
    assert (status, problems) == ("applied", [])
    assert "subtotal >= LIMIT" in (work / "app" / "pricing.py").read_text()
    assert "-if subtotal > LIMIT:\n+if subtotal >= LIMIT:" in patch
    assert ai.patch_files(patch) == ["app/pricing.py"]


@pytest.mark.parametrize(
    ("edit", "expected"),
    [
        (fix_edit(file="tests/test_pricing.py"), "protected path"),
        (fix_edit(file="app/new_module.py"), "not a tracked file"),
    ],
)
def test_apply_edits_rejects_files_outside_the_allowed_source(tmp_path, edit, expected):
    work = git_workspace(tmp_path)
    status, _, problems = ai.apply_edits([edit], cwd=work)
    assert status == "rejected"
    assert expected in problems[0]
    assert (work / "app" / "pricing.py").read_text() == PRICING_BUG


# Missing, empty, blank, and present twice (" = " is in "x = 1" and "y = 2").
@pytest.mark.parametrize("find", ["nope", "", "    ", " = "])
def test_apply_edits_fails_without_changing_anything_when_the_text_is_not_unique(tmp_path, find):
    work = git_workspace(tmp_path)
    edits = [fix_edit(), fix_edit(find=find)]
    status, patch, _ = ai.apply_edits(edits, cwd=work)
    assert (status, patch) == ("failed", "")
    assert (work / "app" / "pricing.py").read_text() == PRICING_BUG


@pytest.mark.parametrize("edits", [None, [], "patch", ["not an object"]])
def test_apply_edits_rejects_a_reply_without_edits(tmp_path, edits):
    work = git_workspace(tmp_path)
    assert ai.apply_edits(edits, cwd=work)[0] == "rejected"


@pytest.mark.parametrize(
    "header",
    [
        "--- a/app/pricing.py\n+++ b/app/pricing.py\n@@ -1,4 +1,4 @@\n",
        # Paths without a/ b/ prefixes and a wrong hunk count, as models often write them.
        "--- app/pricing.py\n+++ app/pricing.py\n@@ -2,9 +2,9 @@\n",
    ],
)
def test_apply_patch_accepts_model_style_diffs(tmp_path, header):
    work = git_workspace(tmp_path)
    patch = work / "fix.patch"
    patch.write_text(
        header + " x = 1\n-if subtotal > LIMIT:\n+if subtotal >= LIMIT:\n     pass\n y = 2\n"
    )
    assert ai.apply_patch(patch, cwd=work)
    assert "subtotal >= LIMIT" in (work / "app" / "pricing.py").read_text()
    assert ai.apply_patch(patch, reverse=True, cwd=work)
    assert (work / "app" / "pricing.py").read_text() == PRICING_BUG


def test_apply_patch_refuses_a_patch_that_does_not_match(tmp_path):
    work = git_workspace(tmp_path)
    patch = work / "fix.patch"
    patch.write_text("--- a/app/pricing.py\n+++ b/app/pricing.py\n@@ -1 +1 @@\n-nope\n+yes\n")
    assert not ai.apply_patch(patch, cwd=work)
    assert (work / "app" / "pricing.py").read_text() == PRICING_BUG


def test_manifest_fix_allows_probe_path_change():
    patch = make_patch(
        "deploy/helm/ecommerce-api/values.yaml",
        "  readinessPath: /readyz",
        "  readinessPath: /ready",
    )
    assert ai.manifest_violations(patch) == []


def test_manifest_fix_rejects_security_removal():
    patch = make_patch(
        "deploy/helm/ecommerce-api/values.yaml", "  runAsNonRoot: true", "  runAsNonRoot: false"
    )
    assert any("security" in p for p in ai.manifest_violations(patch))


def test_manifest_fix_rejects_files_outside_chart():
    assert ai.manifest_violations(make_patch("app/main.py"))


def test_manifest_fix_rejects_harness_values():
    assert ai.manifest_violations(make_patch("deploy/helm/ecommerce-api/values-harness.yaml"))


def test_normalize_risk_defaults_unknown_to_high():
    result = ai.normalize_risk({"risk": "trivial", "confidence": 7, "reason": 'x"y\nz'})
    assert result == {"risk": "high", "confidence": 1.0, "reason": "x y z", "source": "llm"}


def test_normalize_verdict_defaults_to_inconclusive():
    assert ai.normalize_verdict({"verdict": "ship it"})["verdict"] == "inconclusive"


def test_safe_text_strips_json_breaking_characters():
    assert ai.safe_text('a "quoted" {json}\nline') == "a quoted json line"


def test_llm_without_key_raises(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ai.LLMError):
        ai.llm_json("s", "u")


def test_canary_verdict_falls_back_without_key(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    out_file = tmp_path / "out.txt"
    monkeypatch.setenv("HARNESS_OUTPUT_FILE", str(out_file))
    (tmp_path / "b.json").write_text(json.dumps({"requests": 10}))
    (tmp_path / "c.json").write_text(json.dumps({"requests": 10}))
    ai.main(
        [
            "canary-verdict",
            "--baseline",
            str(tmp_path / "b.json"),
            "--canary",
            str(tmp_path / "c.json"),
            "--out",
            str(tmp_path / "v.json"),
        ]
    )
    verdict = json.loads((tmp_path / "v.json").read_text())
    assert verdict["source"] == "fallback"
    assert "AI_VERDICT=inconclusive" in out_file.read_text()


def test_canary_verdict_uses_model(tmp_path, monkeypatch):
    monkeypatch.setattr(
        ai, "llm_json", lambda s, u: {"verdict": "promote", "confidence": 0.9, "reason": "ok"}
    )
    (tmp_path / "b.json").write_text("{}")
    (tmp_path / "c.json").write_text("{}")
    ai.main(
        [
            "canary-verdict",
            "--baseline",
            str(tmp_path / "b.json"),
            "--canary",
            str(tmp_path / "c.json"),
            "--out",
            str(tmp_path / "v.json"),
        ]
    )
    assert json.loads((tmp_path / "v.json").read_text())["verdict"] == "promote"


# ---------------------------------------------------------------- AI security review


def test_security_review_without_key_reports_null_counts(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    out_file = tmp_path / "out.txt"
    monkeypatch.setenv("HARNESS_OUTPUT_FILE", str(out_file))
    ai.main(["security-review", "--out", str(tmp_path / "r.json")])
    assert json.loads((tmp_path / "r.json").read_text())["source"] == "fallback"
    assert "CRITICAL=null" in out_file.read_text()


def test_security_review_counts_findings_by_severity(tmp_path, monkeypatch):
    findings = [
        {"severity": "critical", "file": "app/main.py", "title": "SQL built from input"},
        {"severity": "medium", "file": "app/main.py", "title": "verbose error"},
        {"severity": "unsure", "file": "app/x.py", "title": "unknown level"},
    ]
    monkeypatch.setattr(ai, "llm_json", lambda s, u: {"findings": findings})
    out_file = tmp_path / "out.txt"
    monkeypatch.setenv("HARNESS_OUTPUT_FILE", str(out_file))
    ai.main(["security-review", "--out", str(tmp_path / "r.json")])
    report = json.loads((tmp_path / "r.json").read_text())
    assert report["counts"] == {"critical": 1, "high": 1, "medium": 1, "low": 0}
    outputs = out_file.read_text()
    assert "CRITICAL=1" in outputs and "HIGH=1" in outputs and "LOW=0" in outputs


def test_security_review_rejects_malformed_findings(tmp_path, monkeypatch):
    monkeypatch.setattr(ai, "llm_json", lambda s, u: {"findings": "none"})
    monkeypatch.setenv("HARNESS_OUTPUT_FILE", str(tmp_path / "out.txt"))
    ai.main(["security-review", "--out", str(tmp_path / "r.json")])
    assert json.loads((tmp_path / "r.json").read_text())["source"] == "fallback"
    assert "HIGH=null" in (tmp_path / "out.txt").read_text()


# ---------------------------------------------------------------- evidence


def read_evidence(out_file: Path) -> dict:
    line = [x for x in out_file.read_text().splitlines() if x.startswith("EVIDENCE_JSON=")][-1]
    return json.loads(line.split("=", 1)[1])


def test_security_evidence_turns_unresolved_values_into_null(tmp_path, monkeypatch):
    out_file = tmp_path / "out.txt"
    monkeypatch.setenv("HARNESS_OUTPUT_FILE", str(out_file))
    monkeypatch.setenv("SCAN_SEMGREP_CRITICAL", "0")
    monkeypatch.setenv("SCAN_SEMGREP_HIGH", "<+pipeline.stages.x.output.outputVariables.HIGH>")
    monkeypatch.setenv("SCAN_SEMGREP_MEDIUM", "null")
    evidence.main(["security", "--gate", "publish"])
    data = read_evidence(out_file)
    assert data["scanners"]["semgrep"] == {"critical": 0, "high": None, "medium": None, "low": None}


def test_trivy_counts(tmp_path):
    report = tmp_path / "trivy.json"
    report.write_text(
        json.dumps(
            {
                "Results": [
                    {"Vulnerabilities": [{"Severity": "CRITICAL"}, {"Severity": "HIGH"}]},
                    {"Vulnerabilities": None},
                ]
            }
        )
    )
    assert evidence.trivy_counts(report) == {"critical": 1, "high": 1, "medium": 0, "low": 0}
    assert evidence.trivy_counts(tmp_path / "missing.json")["critical"] is None


def test_release_evidence_does_not_default_to_passed(tmp_path, monkeypatch):
    out_file = tmp_path / "out.txt"
    monkeypatch.setenv("HARNESS_OUTPUT_FILE", str(out_file))
    for name in ("TESTS_PASSED", "PUBLISH_GATE_STATUS", "COVERAGE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DEPLOY_GATE_STATUS", "SUCCEEDED")
    evidence.main(["release"])
    data = read_evidence(out_file)
    assert data["tests"] == {"passed": None, "coverage": None}
    assert data["security"] == {"publish_gate_passed": None, "deploy_gate_passed": True}


def test_canary_evidence_uses_staging_baseline_on_first_deploy(tmp_path, monkeypatch):
    out_file = tmp_path / "out.txt"
    monkeypatch.setenv("HARNESS_OUTPUT_FILE", str(out_file))
    (tmp_path / "base.json").write_text(json.dumps({"requests": 5, "unreachable": 5}))
    (tmp_path / "staging.json").write_text(
        json.dumps({"requests": 50, "error_rate": 0, "p95_ms": 12})
    )
    (tmp_path / "canary.json").write_text(
        json.dumps({"requests": 200, "error_rate": 0, "p95_ms": 14})
    )
    evidence.main(
        [
            "canary",
            "--mode",
            "traditional",
            "--baseline",
            str(tmp_path / "base.json"),
            "--fallback-baseline",
            str(tmp_path / "staging.json"),
            "--canary",
            str(tmp_path / "canary.json"),
        ]
    )
    data = read_evidence(out_file)
    assert data["baseline"]["p95_ms"] == 12
    assert "first" in data["baseline_source"]


# ---------------------------------------------------------------- probe


def test_probe_summary():
    results = [
        {"path": "/health", "status": 200, "ms": 10.0},
        {"path": "/health", "status": 200, "ms": 20.0},
        {"path": "/api/checkout", "status": 500, "ms": 30.0},
        {"path": "/api/checkout", "status": 0, "ms": 5000.0},
    ]
    summary = probe.summarize(results)
    assert summary["requests"] == 4
    assert summary["errors"] == 2
    assert summary["error_rate"] == 0.5
    assert summary["server_errors"] == 1
    assert summary["unreachable"] == 1
    assert summary["by_path"]["/api/checkout"]["errors"] == 2


def test_probe_against_unreachable_service_fails_smoke(tmp_path):
    code = probe.main(
        [
            "--base",
            "http://127.0.0.1:9",
            "--requests",
            "2",
            "--timeout",
            "0.5",
            "--require-success",
            "--out",
            str(tmp_path / "p.json"),
        ]
    )
    assert code == 1
    assert json.loads((tmp_path / "p.json").read_text())["unreachable"] == 2

#!/usr/bin/env python3
"""AI decision steps for the AI-integrated pipeline (story 2).

Each command handles one decision that fixed rules cannot make well, and writes its result as
Harness output variables. The rule that holds for every command:

    AI proposes, policy disposes.

The AI never deploys, approves or merges anything by itself. Its output is evidence for a
Harness OPA policy step (or for the next deterministic step), and every command has a
fail-safe fallback: if the model is unavailable or returns something unusable, the result is
marked source=fallback and the pipeline falls back to the traditional path (human approval or
fixed thresholds).

Commands:
  autofix             Propose and apply a source fix when the initial test run failed.
  manifest-remediate  Propose a Helm chart fix when chart validation failed, and prove it with
                      the same validator. The fix is saved as a patch for a human to merge.
  change-risk         Rate the release risk of the change (low, medium, high).
  canary-verdict      Compare canary traffic with the baseline and recommend promote or rollback.
  security-review     Bounded AI review of the app source. Its severity counts are scanner evidence
                      for the OPA security gate: the AI can add findings, never remove them.

Environment:
  OPENAI_API_KEY   required for a live verdict (without it every command uses its fallback)
  OPENAI_MODEL     default gpt-4o-mini
  OPENAI_BASE_URL  default https://api.openai.com/v1
  AI_TIMEOUT       seconds, default 120
  HARNESS_OUTPUT_FILE  set by Harness; output variables are appended here

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# A source autofix may never touch these: tests, gates, delivery config or dependencies.
AUTOFIX_PROTECTED = (
    "tests/",
    ".harness/",
    "deploy/",
    "security/",
    "scripts/",
    "demos/",
    "pyproject.toml",
    "requirements",
    "Dockerfile",
    "Makefile",
)

# A manifest fix may only touch the chart, and may never remove a security setting.
MANIFEST_ALLOWED_PREFIX = "deploy/helm/"
SECURITY_KEYWORDS = (
    "runAsNonRoot",
    "readOnlyRootFilesystem",
    "allowPrivilegeEscalation",
    "capabilities",
    "- ALL",
    "seccompProfile",
    "RuntimeDefault",
    "automountServiceAccountToken",
    "allowedNamespaces",
    "resources",
    "limits",
)

MAX_AUTOFIX_LINES = 120

SEVERITIES = ("critical", "high", "medium", "low")
REVIEW_DIR = ROOT / "app"
MAX_REVIEW_CHARS = 60000


class LLMError(RuntimeError):
    """The model could not be reached or returned unusable output."""


# --------------------------------------------------------------------------- helpers


def safe_text(value: object, limit: int = 300) -> str:
    """Single-line text that is safe inside a Harness output variable and a JSON payload."""
    text = re.sub(r"[^A-Za-z0-9 .,:;_\-/()%+#=]", " ", str(value))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def write_outputs(values: dict[str, object]) -> None:
    """Append KEY=value lines to $HARNESS_OUTPUT_FILE and echo them to the log."""
    lines = []
    for key, value in values.items():
        if isinstance(value, bool):
            value = "true" if value else "false"
        lines.append(f"{key}={value}")
    for line in lines:
        print(f"output: {line}")
    target = os.environ.get("HARNESS_OUTPUT_FILE")
    if target:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")


def write_report(path: str | None, data: dict) -> None:
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(data, indent=2) + "\n")


def llm_json(system: str, user: str) -> dict:
    """Call an OpenAI-compatible chat completions API and return the JSON object it produced."""
    key = os.environ.get("OPENAI_API_KEY", "")
    if not key or key.startswith("<+"):
        raise LLMError("OPENAI_API_KEY is not set")
    body = json.dumps(
        {
            "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
    ).encode()
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    req = urllib.request.Request(
        base + "/chat/completions",
        data=body,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        timeout = float(os.environ.get("AI_TIMEOUT", "120"))
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content = json.load(resp)["choices"][0]["message"]["content"]
        result = json.loads(content)
    except Exception as exc:  # noqa: BLE001 - any failure means fallback
        raise LLMError(f"model call failed: {type(exc).__name__}: {exc}") from exc
    if not isinstance(result, dict):
        raise LLMError("model did not return a JSON object")
    return result


def git(*args: str, check: bool = False, cwd: Path = ROOT) -> str:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=check)
    return proc.stdout


def clamp_confidence(value: object) -> float:
    try:
        return round(min(1.0, max(0.0, float(value))), 2)
    except (TypeError, ValueError):
        return 0.0


def patch_files(patch: str) -> list[str]:
    files = []
    for line in patch.splitlines():
        if line.startswith("+++ ") or line.startswith("--- "):
            path = line[4:].strip()
            if path == "/dev/null":
                continue
            path = path[2:] if path[:2] in ("a/", "b/") else path
            if path not in files:
                files.append(path)
    return files


def changed_line_count(patch: str) -> int:
    return sum(
        1
        for line in patch.splitlines()
        if (line.startswith("+") or line.startswith("-")) and not line.startswith(("+++", "---"))
    )


def autofix_violations(patch: str) -> list[str]:
    problems = []
    files = patch_files(patch)
    if not files:
        problems.append("patch changes no files")
    for path in files:
        if path.startswith(AUTOFIX_PROTECTED):
            problems.append(f"protected path: {path}")
        elif not path.endswith(".py"):
            problems.append(f"not a Python source file: {path}")
    if changed_line_count(patch) > MAX_AUTOFIX_LINES:
        problems.append(f"patch is larger than {MAX_AUTOFIX_LINES} changed lines")
    return problems


def manifest_violations(patch: str) -> list[str]:
    problems = []
    files = patch_files(patch)
    if not files:
        problems.append("patch changes no files")
    for path in files:
        if not path.startswith(MANIFEST_ALLOWED_PREFIX):
            problems.append(f"outside the Helm chart: {path}")
        if path.endswith("values-harness.yaml"):
            problems.append("values-harness.yaml is managed by the Harness service")
    for line in patch.splitlines():
        if line.startswith("-") and not line.startswith("---"):
            if any(word in line for word in SECURITY_KEYWORDS):
                problems.append(f"removes a security setting: {line[1:].strip()}")
    return problems


def strip_fences(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.strip().startswith("```"))


def apply_patch(patch_path: Path, reverse: bool = False, cwd: Path = ROOT) -> bool:
    # Models write both "a/app/x.py" and "app/x.py" paths, and often wrong hunk line counts.
    error = ""
    for strip in ("-p1", "-p0"):
        args = ["apply", "--recount", "--whitespace=nowarn", strip]
        args += (["-R"] if reverse else []) + [str(patch_path.resolve())]
        proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
        if proc.returncode == 0:
            return True
        error = proc.stderr.strip()
    print(f"git apply failed: {error}")
    return False


def apply_edits(edits: object, cwd: Path = ROOT) -> tuple[str, str, list[str]]:
    """Apply exact find/replace edits to tracked source files: (status, git diff, problems).

    The model names the text to replace instead of writing a unified diff, which small models
    get wrong. The diff is produced by git, and the usual guardrails judge it.
    """
    if not isinstance(edits, list) or not edits or not all(isinstance(e, dict) for e in edits):
        return "rejected", "", ["the model returned no edits"]
    tracked = set(git("ls-files", cwd=cwd).split())
    problems = []
    for edit in edits:
        path = str(edit.get("file", ""))
        if path not in tracked:
            problems.append(f"not a tracked file: {path}")
        elif path.startswith(AUTOFIX_PROTECTED) or Path(path).name.startswith("test_"):
            problems.append(f"protected path: {path}")
        elif not path.endswith(".py"):
            problems.append(f"not a Python source file: {path}")
    if problems:
        return "rejected", "", problems

    changed: list[str] = []
    for edit in edits:
        path, find = str(edit["file"]), str(edit.get("find", ""))
        target = cwd / path
        text = target.read_text()
        if not find.strip() or text.count(find) != 1:
            if changed:
                git("checkout", "--", *changed, cwd=cwd)
            return "failed", "", [f"the text to replace is not found exactly once in {path}"]
        target.write_text(text.replace(find, str(edit.get("replace", "")), 1))
        if path not in changed:
            changed.append(path)

    patch = git("diff", "--", *changed, cwd=cwd)
    if not patch.strip():
        return "failed", "", ["the edits changed nothing"]
    problems = autofix_violations(patch)
    if problems:
        git("checkout", "--", *changed, cwd=cwd)
        return "rejected", patch, problems
    return "applied", patch, []


# --------------------------------------------------------------------------- autofix


def cmd_autofix(args: argparse.Namespace) -> int:
    exit_file = Path(args.exit_file)
    if exit_file.exists() and exit_file.read_text().strip() == "0":
        write_outputs(
            {"AUTOFIX_STATUS": "idle", "AUTOFIX_LINES": 0, "AUTOFIX_DIAGNOSIS": "tests green"}
        )
        return 0

    log = Path(args.log).read_text(errors="ignore")[-12000:] if Path(args.log).exists() else ""
    sources, total = [], 0
    for name in git("ls-files", "*.py").split():
        if name.startswith(AUTOFIX_PROTECTED) or Path(name).name.startswith("test_"):
            continue
        text = (ROOT / name).read_text(errors="ignore")
        if total + len(text) > 60000:
            break
        sources.append(f"### FILE: {name}\n{text}")
        total += len(text)

    out = Path(args.out)
    try:
        result = llm_json(
            "You are a CI repair agent. Fix the application SOURCE so the failing tests pass. "
            "Never change tests, configuration or dependencies. Make the smallest change. "
            'Reply with JSON: {"diagnosis": "<one sentence>", "edits": [{"file": "<path as in '
            'the FILE headers>", "find": "<exact text copied from that file, unique in it>", '
            '"replace": "<the corrected text>"}]}',
            "PYTEST LOG (tail):\n" + log + "\n\nSOURCE:\n" + "\n".join(sources),
        )
    except LLMError as exc:
        print(f"AI unavailable, no autofix: {exc}")
        write_outputs(
            {
                "AUTOFIX_STATUS": "fallback",
                "AUTOFIX_LINES": 0,
                "AUTOFIX_DIAGNOSIS": "AI unavailable",
            }
        )
        return 0

    diagnosis = safe_text(result.get("diagnosis", ""))
    status, patch, problems = apply_edits(result.get("edits"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(patch)
    lines = changed_line_count(patch)

    if status == "rejected":
        print("Autofix REJECTED by guardrails: " + "; ".join(problems))
    elif status == "failed":
        print("Autofix edits did not apply. The final test run decides: " + "; ".join(problems))
        print(json.dumps(result.get("edits"), indent=2)[:4000])
    else:
        print(f"Autofix applied to the workspace ({lines} changed lines): {diagnosis}")
    write_outputs(
        {"AUTOFIX_STATUS": status, "AUTOFIX_LINES": lines, "AUTOFIX_DIAGNOSIS": diagnosis}
    )
    return 0


# --------------------------------------------------------------------------- manifests


def cmd_manifest_remediate(args: argparse.Namespace) -> int:
    report = json.loads(Path(args.report).read_text()) if Path(args.report).exists() else {}
    if report.get("passed") is True:
        write_outputs({"MANIFEST_FIX_STATUS": "idle", "MANIFEST_FIX_DIAGNOSIS": "chart valid"})
        return 0

    chart = ROOT / "deploy" / "helm" / "ecommerce-api"
    files = sorted(p for p in chart.rglob("*") if p.is_file() and p.name != "values-harness.yaml")
    chart_text = "\n".join(
        f"### FILE: {p.relative_to(ROOT)}\n{p.read_text(errors='ignore')}" for p in files
    )
    routes = "\n".join(
        line.strip()
        for line in (ROOT / "app" / "main.py").read_text().splitlines()
        if line.strip().startswith("@app.")
    )
    out = Path(args.out)
    try:
        result = llm_json(
            "You are a Kubernetes manifest remediation agent. Chart validation failed. Find the "
            "root cause and fix ONLY files under deploy/helm/. Never weaken a security setting, "
            "a probe, a resource limit or the namespace allowlist. Reply with JSON: "
            '{"diagnosis": "<one sentence>", "confidence": 0.0-1.0, "patch": "<unified diff, '
            'git apply format, paths relative to the repo root>"}',
            "VALIDATION PROBLEMS:\n"
            + "\n".join(report.get("problems", []))
            + "\n\nAPPLICATION ROUTES (app/main.py):\n"
            + routes
            + "\n\nCHART:\n"
            + chart_text,
        )
    except LLMError as exc:
        print(f"AI unavailable, no remediation: {exc}")
        write_outputs(
            {"MANIFEST_FIX_STATUS": "fallback", "MANIFEST_FIX_DIAGNOSIS": "AI unavailable"}
        )
        return 0

    patch = strip_fences(str(result.get("patch", ""))).strip() + "\n"
    diagnosis = safe_text(result.get("diagnosis", ""))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(patch)

    problems = manifest_violations(patch)
    if problems:
        print("Remediation REJECTED by guardrails: " + "; ".join(problems))
        write_outputs({"MANIFEST_FIX_STATUS": "rejected", "MANIFEST_FIX_DIAGNOSIS": diagnosis})
        return 0
    if not apply_patch(out):
        write_outputs({"MANIFEST_FIX_STATUS": "unverified", "MANIFEST_FIX_DIAGNOSIS": diagnosis})
        return 0
    # Prove the fix with the same deterministic validator, then take it back out: Harness
    # deploys the chart from Git, so a human merges the patch. The AI does not change the release.
    verified = (
        subprocess.run([str(ROOT / "scripts" / "validate-manifests.sh")], cwd=ROOT).returncode == 0
    )
    apply_patch(out, reverse=True)
    status = "verified" if verified else "unverified"
    print(f"Proposed chart fix {status} by validate-manifests.sh. Patch saved to {out}.")
    write_outputs({"MANIFEST_FIX_STATUS": status, "MANIFEST_FIX_DIAGNOSIS": diagnosis})
    return 0


# --------------------------------------------------------------------------- change risk


def collect_change(base: str | None) -> dict:
    """Files and line counts of the change: committed diff plus any autofix in the workspace."""
    candidates = [base] if base else []
    candidates += ["origin/main", "HEAD~1"]
    diff_base = None
    for ref in candidates:
        if not ref or not git("rev-parse", "--verify", "--quiet", ref).strip():
            continue
        merge_base = git("merge-base", "HEAD", ref).strip() or ref
        if merge_base and merge_base != git("rev-parse", "HEAD").strip():
            diff_base = merge_base
            break
    committed = git("diff", "--unified=3", diff_base, "HEAD") if diff_base else ""
    workspace = git("diff", "--unified=3")
    patch = committed + workspace
    return {
        "base": diff_base or "unknown",
        "files": sorted(set(patch_files(patch))),
        "lines_changed": changed_line_count(patch),
        "autofix_applied": bool(workspace.strip()),
        "patch": patch,
    }


def normalize_risk(result: dict) -> dict:
    risk = str(result.get("risk", "")).lower()
    if risk not in ("low", "medium", "high"):
        risk = "high"
    return {
        "risk": risk,
        "confidence": clamp_confidence(result.get("confidence")),
        "reason": safe_text(result.get("reason", "")),
        "source": "llm",
    }


def cmd_change_risk(args: argparse.Namespace) -> int:
    change = collect_change(args.base)
    if not change["files"]:
        ai = {"risk": "unknown", "confidence": 0.0, "reason": "no diff found", "source": "fallback"}
    else:
        try:
            ai = normalize_risk(
                llm_json(
                    "You are a release-risk reviewer for an ecommerce checkout API. Rate the risk "
                    "that this change breaks pricing, checkout, availability or security in "
                    "production. Consider what the code does, not only its size. Reply with JSON: "
                    '{"risk": "low|medium|high", "confidence": 0.0-1.0, '
                    '"reason": "<one sentence>", "concerns": ["..."]}',
                    f"Files: {change['files']}\nLines changed: {change['lines_changed']}\n"
                    f"AI autofix applied in this run: {change['autofix_applied']}\n\n"
                    f"DIFF:\n{change['patch'][:20000]}",
                )
            )
        except LLMError as exc:
            print(f"AI unavailable: {exc}")
            ai = {
                "risk": "unknown",
                "confidence": 0.0,
                "reason": "AI unavailable",
                "source": "fallback",
            }

    files = [safe_text(f, 200) for f in change["files"]][:50]
    payload = {
        "change": {
            "files": files,
            "lines_changed": change["lines_changed"],
            "autofix_applied": change["autofix_applied"],
        },
        "ai": ai,
    }
    print(json.dumps(payload, indent=2))
    write_report(args.out, payload)
    write_outputs(
        {
            "CHANGE_RISK": ai["risk"],
            "CHANGE_CONFIDENCE": ai["confidence"],
            "CHANGE_SOURCE": ai["source"],
            "CHANGE_REASON": ai["reason"],
            "CHANGE_JSON": json.dumps(payload, separators=(",", ":")),
        }
    )
    return 0


# --------------------------------------------------------------------------- canary


def normalize_verdict(result: dict) -> dict:
    verdict = str(result.get("verdict", "")).lower()
    if verdict not in ("promote", "rollback", "inconclusive"):
        verdict = "inconclusive"
    return {
        "verdict": verdict,
        "confidence": clamp_confidence(result.get("confidence")),
        "reason": safe_text(result.get("reason", "")),
        "source": "llm",
    }


def cmd_canary_verdict(args: argparse.Namespace) -> int:
    baseline = json.loads(Path(args.baseline).read_text())
    canary = json.loads(Path(args.canary).read_text())
    try:
        verdict = normalize_verdict(
            llm_json(
                "You are a canary analysis engineer. Compare traffic served while a canary pod "
                "takes part (CANARY) with the stable version (BASELINE). Look at error rate, "
                "server errors versus client errors, latency percentiles and per-endpoint "
                "differences. Small noise is normal; a pattern on checkout or pricing is not. "
                "Reply with JSON: "
                '{"verdict": "promote|rollback|inconclusive", "confidence": 0.0-1.0, '
                '"reason": "<one sentence>"}',
                f"BASELINE:\n{json.dumps(baseline)}\n\nCANARY:\n{json.dumps(canary)}",
            )
        )
    except LLMError as exc:
        print(f"AI unavailable: {exc}")
        verdict = {
            "verdict": "inconclusive",
            "confidence": 0.0,
            "reason": "AI unavailable",
            "source": "fallback",
        }
    print(json.dumps(verdict, indent=2))
    write_report(args.out, verdict)
    write_outputs(
        {
            "AI_VERDICT": verdict["verdict"],
            "AI_VERDICT_CONFIDENCE": verdict["confidence"],
            "AI_VERDICT_SOURCE": verdict["source"],
            "AI_VERDICT_REASON": verdict["reason"],
            "AI_VERDICT_JSON": json.dumps(verdict, separators=(",", ":")),
        }
    )
    return 0


# --------------------------------------------------------------------------- security review


def review_sources() -> str:
    sources, total = [], 0
    for path in sorted(REVIEW_DIR.rglob("*.py")):
        text = path.read_text(errors="ignore")
        if total + len(text) > MAX_REVIEW_CHARS:
            break
        sources.append(f"### FILE: {path.relative_to(ROOT)}\n{text}")
        total += len(text)
    return "\n".join(sources)


def normalize_findings(result: dict) -> list[dict]:
    raw = result.get("findings")
    if not isinstance(raw, list):
        raise LLMError("findings is not a list")
    findings = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        severity = str(item.get("severity", "")).lower()
        if severity not in SEVERITIES:
            severity = "high"
        findings.append(
            {
                "severity": severity,
                "file": safe_text(item.get("file", ""), 200),
                "title": safe_text(item.get("title", "")),
            }
        )
    return findings


def cmd_security_review(args: argparse.Namespace) -> int:
    counts: dict[str, int | None] = dict.fromkeys(SEVERITIES)
    findings: list[dict] = []
    source = "fallback"
    try:
        findings = normalize_findings(
            llm_json(
                "You are an application security reviewer for an ecommerce checkout API written "
                "in Python. Report only issues with a concrete exploit path: injection, broken "
                "authentication or authorization, secrets in code, unsafe deserialization, path "
                "traversal, SSRF, unsafe subprocess or eval, insecure defaults. Do not report "
                "style or theoretical issues. Reply with JSON: "
                '{"findings": [{"severity": "critical|high|medium|low", "file": "<path>", '
                '"title": "<one sentence>"}]} and an empty list when there is nothing to report.',
                "SOURCE:\n" + review_sources(),
            )
        )
        counts = {s: sum(1 for f in findings if f["severity"] == s) for s in SEVERITIES}
        source = "llm"
    except LLMError as exc:
        print(f"AI unavailable, no security review: {exc}")

    write_report(args.out, {"source": source, "counts": counts, "findings": findings})
    write_outputs({s.upper(): "null" if counts[s] is None else counts[s] for s in SEVERITIES})
    return 0


# --------------------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AI decision steps (story 2)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("autofix")
    p.add_argument("--log", default="reports/pytest-initial.log")
    p.add_argument("--exit-file", default="reports/initial_exit.txt")
    p.add_argument("--out", default="reports/autofix.patch")
    p.set_defaults(func=cmd_autofix)

    p = sub.add_parser("manifest-remediate")
    p.add_argument("--report", default="reports/manifests.json")
    p.add_argument("--out", default="reports/manifest-fix.patch")
    p.set_defaults(func=cmd_manifest_remediate)

    p = sub.add_parser("change-risk")
    p.add_argument("--base", default=None, help="Git ref to diff against (default origin/main)")
    p.add_argument("--out", default="reports/change-risk.json")
    p.set_defaults(func=cmd_change_risk)

    p = sub.add_parser("canary-verdict")
    p.add_argument("--baseline", required=True)
    p.add_argument("--canary", required=True)
    p.add_argument("--out", default="reports/canary-verdict.json")
    p.set_defaults(func=cmd_canary_verdict)

    p = sub.add_parser("security-review")
    p.add_argument("--out", default="reports/ai-security-review.json")
    p.set_defaults(func=cmd_security_review)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

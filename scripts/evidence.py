#!/usr/bin/env python3
"""Build the JSON payload for a Harness OPA Policy step.

Deterministic: no AI here. Each command reads step outputs (passed in as environment variables
by the pipeline) and report files, and writes one compact JSON document to the output variable
EVIDENCE_JSON. The Policy step sends that document to the policy set as its input.

An unresolved Harness expression (for example "<+pipeline...>" or "null") becomes JSON null,
so the policy sees missing evidence and denies. Nothing defaults to "passed".

Commands:
  security --gate publish|deploy [--trivy-report FILE]
      env: SCAN_<SCANNER>_<CRITICAL|HIGH|MEDIUM|LOW>, e.g. SCAN_SEMGREP_HIGH
  release
      env: TARGET_NAMESPACE TARGET_ENV ARTIFACT_TAG ARTIFACT_COMMIT TESTS_PASSED COVERAGE
           MANIFESTS_PASSED SMOKE_PASSED STAGE_SMOKE_PASSED PUBLISH_GATE_STATUS
           DEPLOY_GATE_STATUS FREEZE_ACTIVE
  canary --mode traditional|ai --baseline FILE --canary FILE [--fallback-baseline FILE] [--ai FILE]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

SEVERITIES = ("critical", "high", "medium", "low")
SUCCESS_STATUSES = {"SUCCEEDED", "SUCCESS"}


def resolved(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if not value or value.lower() in ("null", "none") or value.startswith("<+"):
        return None
    return value


def env(name: str) -> str | None:
    return resolved(os.environ.get(name))


def env_int(name: str) -> int | None:
    value = env(name)
    try:
        return int(float(value)) if value is not None else None
    except ValueError:
        return None


def env_float(name: str) -> float | None:
    value = env(name)
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


def env_bool(name: str) -> bool | None:
    value = env(name)
    if value is None:
        return None
    return value.lower() in ("true", "1", "yes", "passed", "success", "succeeded")


def status_passed(name: str) -> bool | None:
    value = env(name)
    return None if value is None else value.upper() in SUCCESS_STATUSES


def emit(payload: dict) -> int:
    text = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    print(json.dumps(payload, indent=2, sort_keys=True))
    target = os.environ.get("HARNESS_OUTPUT_FILE")
    if target:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(f"EVIDENCE_JSON={text}\n")
    return 0


def trivy_counts(report: Path) -> dict:
    """Count vulnerabilities by severity in a Trivy JSON report."""
    if not report.exists():
        return {sev: None for sev in SEVERITIES}
    data = json.loads(report.read_text())
    counts = dict.fromkeys(SEVERITIES, 0)
    for result in data.get("Results") or []:
        for vuln in result.get("Vulnerabilities") or []:
            sev = str(vuln.get("Severity", "")).lower()
            if sev in counts:
                counts[sev] += 1
    return counts


def cmd_security(args: argparse.Namespace) -> int:
    scanners: dict[str, dict] = {}
    for key in os.environ:
        if not key.startswith("SCAN_"):
            continue
        name, _, sev = key[len("SCAN_") :].rpartition("_")
        if sev.lower() in SEVERITIES and name:
            scanners.setdefault(name.lower(), {})[sev.lower()] = env_int(key)
    for result in scanners.values():
        for sev in SEVERITIES:
            result.setdefault(sev, None)
    if args.trivy_report:
        scanners["trivy"] = trivy_counts(Path(args.trivy_report))
    return emit({"gate": args.gate, "scanners": scanners})


def cmd_release(_: argparse.Namespace) -> int:
    return emit(
        {
            "target": {"namespace": env("TARGET_NAMESPACE"), "environment": env("TARGET_ENV")},
            "artifact": {"tag": env("ARTIFACT_TAG"), "commit": env("ARTIFACT_COMMIT")},
            "tests": {"passed": env_bool("TESTS_PASSED"), "coverage": env_float("COVERAGE")},
            "manifests": {"passed": env_bool("MANIFESTS_PASSED")},
            "staging": {
                "smoke_passed": env_bool("SMOKE_PASSED"),
                "stage_smoke_passed": env_bool("STAGE_SMOKE_PASSED"),
            },
            "security": {
                "publish_gate_passed": status_passed("PUBLISH_GATE_STATUS"),
                "deploy_gate_passed": status_passed("DEPLOY_GATE_STATUS"),
            },
            "freeze": {"active": bool(env_bool("FREEZE_ACTIVE"))},
        }
    )


def load(path: str | None) -> dict | None:
    if path and Path(path).exists():
        return json.loads(Path(path).read_text())
    return None


def metrics(probe: dict | None) -> dict | None:
    if not probe:
        return None
    return {k: probe.get(k) for k in ("requests", "error_rate", "p95_ms", "server_errors")}


def cmd_canary(args: argparse.Namespace) -> int:
    baseline = load(args.baseline)
    note = "stable production-sim version"
    # First deployment: there is no stable version to compare with, so use the staging run of
    # the same image as the reference.
    if (
        not baseline
        or not baseline.get("requests")
        or baseline.get("unreachable") == baseline.get("requests")
    ):
        baseline = load(args.fallback_baseline)
        note = "staging run of this image (first production-sim deployment)"
    payload = {
        "mode": args.mode,
        "baseline": metrics(baseline) or {},
        "baseline_source": note,
        "canary": metrics(load(args.canary)) or {},
    }
    if args.mode == "ai":
        payload["ai"] = load(args.ai) or {
            "verdict": "inconclusive",
            "confidence": 0,
            "source": "fallback",
            "reason": "no AI verdict file",
        }
    return emit(payload)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build OPA policy payloads")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("security")
    p.add_argument("--gate", required=True, choices=["publish", "deploy"])
    p.add_argument("--trivy-report")
    p.set_defaults(func=cmd_security)

    sub.add_parser("release").set_defaults(func=cmd_release)

    p = sub.add_parser("canary")
    p.add_argument("--mode", required=True, choices=["traditional", "ai"])
    p.add_argument("--baseline", required=True)
    p.add_argument("--fallback-baseline")
    p.add_argument("--canary", required=True)
    p.add_argument("--ai")
    p.set_defaults(func=cmd_canary)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

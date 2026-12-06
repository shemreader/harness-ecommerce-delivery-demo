#!/usr/bin/env python3
"""Synthetic traffic probe for ecommerce-api.

Sends a fixed mix of read and write requests to a running service and writes summary
statistics as JSON. The pipeline uses it for:
  - smoke tests (--requests 5, --require-success), and
  - canary analysis (a baseline run against the stable version, then a run while the canary
    serves part of the traffic).

Standard library only, so it runs in any python:3.x container.

Usage:
  python3 scripts/probe.py --base http://ecommerce-api --requests 200 --out reports/probe.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# (method, path, body). Weighted toward catalog reads, like a real shop.
REQUEST_MIX: list[tuple[str, str, dict | None]] = [
    ("GET", "/api/products", None),
    ("GET", "/api/products", None),
    ("GET", "/health", None),
    ("GET", "/ready", None),
    ("POST", "/api/cart/quote", {"items": [{"sku": "MUG-CER-01", "quantity": 2}]}),
    (
        "POST",
        "/api/checkout",
        {"items": [{"sku": "MUG-CER-01", "quantity": 1}], "promo_code": "DEMO10"},
    ),
]


def send(base: str, method: str, path: str, body: dict | None, timeout: float) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base.rstrip("/") + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
    except urllib.error.HTTPError as exc:
        status = exc.code
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        status = 0
    elapsed_ms = (time.perf_counter() - started) * 1000
    return {"path": path, "status": status, "ms": elapsed_ms}


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(pct / 100 * (len(ordered) - 1))))
    return ordered[index]


def summarize(results: list[dict]) -> dict:
    total = len(results)
    errors = [r for r in results if not 200 <= r["status"] < 300]
    latencies = [r["ms"] for r in results if r["status"]]
    by_path: dict[str, dict] = {}
    for r in results:
        entry = by_path.setdefault(r["path"], {"requests": 0, "errors": 0, "statuses": {}})
        entry["requests"] += 1
        entry["errors"] += 0 if 200 <= r["status"] < 300 else 1
        key = str(r["status"])
        entry["statuses"][key] = entry["statuses"].get(key, 0) + 1
    return {
        "requests": total,
        "errors": len(errors),
        "error_rate": round(len(errors) / total, 4) if total else 1.0,
        "server_errors": sum(1 for r in results if r["status"] >= 500),
        "unreachable": sum(1 for r in results if r["status"] == 0),
        "p50_ms": round(percentile(latencies, 50), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "mean_ms": round(statistics.fmean(latencies), 2) if latencies else 0.0,
        "by_path": by_path,
    }


def run(base: str, requests: int, concurrency: int, timeout: float) -> dict:
    plan = [REQUEST_MIX[i % len(REQUEST_MIX)] for i in range(requests)]
    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
        results = list(pool.map(lambda item: send(base, *item, timeout), plan))
    summary = summarize(results)
    summary["base"] = base
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True, help="Service URL, e.g. http://ecommerce-api")
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument("--out", help="Write the JSON summary to this file")
    parser.add_argument(
        "--require-success",
        action="store_true",
        help="Exit 1 unless every request returned 2xx (smoke-test mode)",
    )
    args = parser.parse_args(argv)

    summary = run(args.base, args.requests, args.concurrency, args.timeout)
    text = json.dumps(summary, indent=2)
    print(text)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text + "\n")
    if args.require_success and summary["errors"]:
        print(f"Smoke test FAILED: {summary['errors']} of {summary['requests']} requests failed.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

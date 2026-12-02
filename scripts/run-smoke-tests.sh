#!/usr/bin/env bash
# HTTP smoke tests against a running ecommerce-api.
# Usage: scripts/run-smoke-tests.sh [base_url]   (default http://127.0.0.1:8000)
set -euo pipefail

BASE_URL="${1:-http://127.0.0.1:8000}"
fail=0

check() {
  local name="$1" expected="$2" actual="$3"
  if [[ "$actual" == "$expected" ]]; then
    echo "PASS $name ($actual)"
  else
    echo "FAIL $name (expected $expected, got $actual)"
    fail=$((fail + 1))
  fi
}

status() { curl -s -o /dev/null -w '%{http_code}' "$@"; }

check "GET /health" 200 "$(status "$BASE_URL/health")"
check "GET /ready" 200 "$(status "$BASE_URL/ready")"
check "GET /api/products" 200 "$(status "$BASE_URL/api/products")"
check "POST /api/cart/quote" 200 "$(status -X POST -H 'Content-Type: application/json' \
  -d '{"items":[{"sku":"MUG-CER-01","quantity":2}]}' "$BASE_URL/api/cart/quote")"
check "POST /api/checkout (simulated)" 200 "$(status -X POST -H 'Content-Type: application/json' \
  -d '{"items":[{"sku":"MUG-CER-01","quantity":1}],"promo_code":"DEMO10"}' "$BASE_URL/api/checkout")"

if [[ "$fail" -gt 0 ]]; then
  echo "Smoke tests FAILED: $fail check(s)."
  exit 1
fi
echo "Smoke tests passed."

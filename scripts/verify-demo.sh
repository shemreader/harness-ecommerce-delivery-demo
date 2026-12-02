#!/usr/bin/env bash
# Local preflight: reports PASS / FAIL / SKIP for app, tests, image, manifests and
# Harness prerequisites. Changes nothing except the test caches.
#
# Usage: scripts/verify-demo.sh [--with-docker]
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

WITH_DOCKER=0
[[ "${1:-}" == "--with-docker" ]] && WITH_DOCKER=1

pass=0; fail=0; skip=0
report() {
  local status="$1" name="$2"
  printf '%-5s %s\n' "$status" "$name"
  case "$status" in
    PASS) pass=$((pass + 1)) ;;
    FAIL) fail=$((fail + 1)) ;;
    SKIP) skip=$((skip + 1)) ;;
  esac
}
run() {
  local name="$1"; shift
  if "$@" >/dev/null 2>&1; then report PASS "$name"; else report FAIL "$name"; fi
}

run "venv present" test -x .venv/bin/python
run "lint and format (ruff)" ./.venv/bin/ruff check .
run "tests and 80% coverage gate" ./.venv/bin/pytest -q
run "manifests render and meet security rules" ./scripts/validate-manifests.sh

if [[ "$WITH_DOCKER" -eq 1 ]]; then
  if command -v docker >/dev/null 2>&1; then
    run "container build (test + runtime stages)" ./scripts/local-build.sh verify
  else
    report SKIP "container build (docker not installed)"
  fi
else
  report SKIP "container build (run with --with-docker)"
fi

if [[ -f .env ]]; then
  report PASS ".env present (local only, never committed)"
else
  report SKIP ".env not present (only needed for live Harness runs)"
fi

echo
echo "Summary: ${pass} passed, ${fail} failed, ${skip} skipped."
[[ "$fail" -eq 0 ]]

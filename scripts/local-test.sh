#!/usr/bin/env bash
# Lint, format check, unit/integration tests and the 80% coverage gate.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -x .venv/bin/pytest ]]; then
  echo "Virtualenv missing. Run scripts/local-setup.sh first." >&2
  exit 1
fi

echo "== ruff check"
./.venv/bin/ruff check .
echo "== ruff format --check"
./.venv/bin/ruff format --check .
echo "== pytest with coverage (fail_under=80 from pyproject.toml)"
./.venv/bin/pytest --cov=app --cov-report=term-missing

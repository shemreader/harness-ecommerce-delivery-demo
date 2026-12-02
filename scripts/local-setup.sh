#!/usr/bin/env bash
# Create the project virtualenv inside this project folder and install pinned dependencies.
# Nothing is installed outside .venv.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON_BIN:-python3}"

if [[ ! -d .venv ]]; then
  "$PYTHON_BIN" -m venv .venv
fi

./.venv/bin/python -m pip install --quiet --upgrade pip
./.venv/bin/python -m pip install --quiet -r requirements.txt

echo "Virtualenv ready: $ROOT/.venv"
./.venv/bin/python --version

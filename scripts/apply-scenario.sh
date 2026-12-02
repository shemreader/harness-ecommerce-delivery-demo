#!/usr/bin/env bash
# Apply one failure scenario to a new local branch from a clean main.
#
# Usage: scripts/apply-scenario.sh <build-failure|security-finding|deployment-failure>
#
# Safety:
#   - Refuses if the working tree has any uncommitted change.
#   - Refuses if the scenario branch already exists (never overwrites it).
#   - Applies only the matching patch in demos/scenarios/ and commits it locally.
#   - Nothing is pushed.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

SCENARIO="${1:-}"
case "$SCENARIO" in
  build-failure|security-finding|deployment-failure) ;;
  *)
    echo "Usage: $0 <build-failure|security-finding|deployment-failure>" >&2
    exit 64
    ;;
esac

PATCH="demos/scenarios/${SCENARIO}.patch"
BRANCH="demo/${SCENARIO}"

[[ -f "$PATCH" ]] || { echo "Missing patch: $PATCH" >&2; exit 1; }
[[ -d .git || -f .git ]] || { echo "Not a git repository. Run 'git init' and commit main first." >&2; exit 1; }

if [[ -n "$(git status --porcelain)" ]]; then
  echo "Refusing: working tree has uncommitted changes. Commit or stash them first." >&2
  git status --short >&2
  exit 1
fi

if git rev-parse --verify --quiet "refs/heads/${BRANCH}" >/dev/null; then
  echo "Refusing: branch ${BRANCH} already exists. Run scripts/reset-scenario.sh first." >&2
  exit 1
fi

git checkout --quiet main
git checkout --quiet -b "$BRANCH"
git apply --index "$PATCH"
git commit --quiet -m "demo: seed ${SCENARIO} scenario" \
  -m "Applied from ${PATCH}. Local demo commit only; not pushed."

echo "Applied ${SCENARIO} on branch ${BRANCH}:"
git --no-pager show --stat --oneline HEAD

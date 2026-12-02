#!/usr/bin/env bash
# Return to a clean main and remove the local demo scenario branches created by
# apply-scenario.sh. Only these branches are considered:
#   demo/build-failure, demo/security-finding, demo/deployment-failure
#
# A branch is deleted only if it holds exactly one commit beyond main and that commit
# is the seeded "demo: seed ..." commit. Anything else (for example, an agent fix or a
# user commit) is left in place and reported. Nothing outside the demo branches is touched.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

[[ -d .git || -f .git ]] || { echo "Not a git repository." >&2; exit 1; }

if [[ -n "$(git status --porcelain)" ]]; then
  echo "Refusing: uncommitted changes present. Commit or stash them first." >&2
  git status --short >&2
  exit 1
fi

git checkout --quiet main
echo "Switched to main."

for scenario in build-failure security-finding deployment-failure; do
  branch="demo/${scenario}"
  if ! git rev-parse --verify --quiet "refs/heads/${branch}" >/dev/null; then
    echo "skip   ${branch} (not present)"
    continue
  fi

  ahead="$(git rev-list --count "main..${branch}")"
  subject="$(git log -1 --format=%s "${branch}")"

  if [[ "$ahead" == "1" && "$subject" == "demo: seed ${scenario} scenario" ]]; then
    git branch -D "$branch" >/dev/null
    echo "deleted ${branch} (seeded commit only)"
  else
    echo "KEPT    ${branch}: ${ahead} commit(s) beyond main, latest subject: '${subject}'."
    echo "        Review it manually. This script does not delete work it did not create."
  fi
done

echo "Reset complete. main is checked out and the demo scenario branches are removed where safe."

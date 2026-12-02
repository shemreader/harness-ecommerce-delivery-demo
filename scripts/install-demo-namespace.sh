#!/usr/bin/env bash
# Create the demo namespaces. Requires an explicit kube context and namespace.
#
# Usage:
#   scripts/install-demo-namespace.sh --context <ctx> --namespace ecommerce-staging [--dry-run]
#
# Safety:
#   - --context is required. There is no default context.
#   - --namespace must be exactly one of the two allowed demo namespaces.
#   - Contexts whose names look like production are refused.
#   - --dry-run uses server-side dry run and changes nothing.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ALLOWED_NAMESPACES=("ecommerce-staging" "ecommerce-production-sim")

usage() {
  sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
  exit 64
}

CONTEXT=""
NAMESPACE=""
DRY_RUN=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --context) CONTEXT="${2:-}"; shift 2 ;;
    --namespace) NAMESPACE="${2:-}"; shift 2 ;;
    --dry-run) DRY_RUN="--dry-run=server"; shift ;;
    -h|--help) usage ;;
    *) echo "Unknown argument: $1" >&2; usage ;;
  esac
done

[[ -n "$CONTEXT" ]] || { echo "Refusing: --context is required." >&2; exit 64; }
[[ -n "$NAMESPACE" ]] || { echo "Refusing: --namespace is required." >&2; exit 64; }

ok=0
for allowed in "${ALLOWED_NAMESPACES[@]}"; do
  [[ "$NAMESPACE" == "$allowed" ]] && ok=1
done
if [[ "$ok" -ne 1 ]]; then
  echo "Refusing: namespace '$NAMESPACE' is not an allowed demo namespace." >&2
  echo "Allowed: ${ALLOWED_NAMESPACES[*]}" >&2
  exit 65
fi

if [[ "$CONTEXT" =~ [Pp][Rr][Oo][Dd] && ! "$CONTEXT" =~ [Ss][Ii][Mm] ]]; then
  echo "Refusing: context '$CONTEXT' looks like a production context." >&2
  exit 65
fi

command -v kubectl >/dev/null 2>&1 || { echo "kubectl is required." >&2; exit 2; }

if [[ "$NAMESPACE" == "ecommerce-staging" ]]; then
  manifest="$ROOT/deploy/kubernetes/base/namespace-staging.yaml"
else
  manifest="$ROOT/deploy/kubernetes/base/namespace-production-sim.yaml"
fi

echo "Context:   $CONTEXT"
echo "Namespace: $NAMESPACE ${DRY_RUN:+(dry run)}"

# shellcheck disable=SC2086
kubectl --context "$CONTEXT" apply -f "$manifest" $DRY_RUN

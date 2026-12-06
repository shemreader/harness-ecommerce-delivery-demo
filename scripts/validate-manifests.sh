#!/usr/bin/env bash
# Lint and render the Helm chart for both demo environments, then check the security
# settings in the rendered output. Does not contact any cluster.
#
# Usage: scripts/validate-manifests.sh [--json <file>]
#   --json <file>  also write a machine-readable result (used by the pipeline's OPA gate).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

JSON_OUT=""
if [[ "${1:-}" == "--json" ]]; then
  JSON_OUT="${2:?--json needs a file path}"
fi

if ! command -v helm >/dev/null 2>&1; then
  echo "helm is required." >&2
  exit 2
fi

CHART="deploy/helm/ecommerce-api"
ENVIRONMENTS="demo_staging demo_production_sim"
ALLOWED_NAMESPACES="ecommerce-staging ecommerce-production-sim"
failures=0
problems=()

fail() {
  echo "   FAIL: $1"
  problems+=("$1")
  failures=$((failures + 1))
}

echo "== helm lint"
for env in $ENVIRONMENTS; do
  if ! helm lint "$CHART" -f "$CHART/values-${env}.yaml" >/dev/null; then
    fail "helm lint failed for ${env}"
  fi
done

for env in $ENVIRONMENTS; do
  echo "== helm template (${env})"
  rendered="$(mktemp)"
  if ! helm template ecommerce-api "$CHART" -f "$CHART/values-${env}.yaml" > "$rendered"; then
    fail "helm template failed for ${env}"
    rm -f "$rendered"
    continue
  fi

  # Namespace must be one of the two allowed demo namespaces.
  ns_seen="$(awk '/^  namespace:/ {print $2}' "$rendered" | sort -u)"
  [[ -n "$ns_seen" ]] || fail "${env}: no namespace rendered"
  for ns in $ns_seen; do
    case " $ALLOWED_NAMESPACES " in
      *" $ns "*) echo "   namespace ok: $ns" ;;
      *) fail "${env}: namespace not in allowlist: $ns" ;;
    esac
  done

  # Security and probe settings that must always be present.
  # Extended regular expressions. Probe paths are anchored to end of line so that
  # "path: /readyz" does not satisfy "path: /ready".
  checks=(
    "runAsNonRoot: true"
    "allowPrivilegeEscalation: false"
    "readOnlyRootFilesystem: true"
    "- ALL"
    "type: RuntimeDefault"
    "automountServiceAccountToken: false"
    "path: /ready[[:space:]]*$"
    "path: /health[[:space:]]*$"
  )
  for check in "${checks[@]}"; do
    if grep -qE -- "$check" "$rendered"; then
      echo "   present: $check"
    else
      fail "${env}: missing: $check"
    fi
  done

  # Kinds and settings that must never appear in the demo manifests.
  for forbidden in "kind: ClusterRole" "kind: ClusterRoleBinding" "kind: Ingress" "kind: Namespace" \
    "privileged: true" "hostNetwork: true" "hostPath:"; do
    if grep -qF -- "$forbidden" "$rendered"; then
      fail "${env}: forbidden setting found: $forbidden"
    fi
  done

  rm -f "$rendered"
done

# The chart must refuse any namespace outside the allowlist.
echo "== namespace guard"
if helm template ecommerce-api "$CHART" --set namespace=default >/dev/null 2>&1; then
  fail "chart rendered for namespace 'default'; the namespace guard is broken"
else
  echo "   guard ok: namespace 'default' refused"
fi

if [[ -n "$JSON_OUT" ]]; then
  mkdir -p "$(dirname "$JSON_OUT")"
  printf '%s\n' "${problems[@]+"${problems[@]}"}" | python3 -c '
import json, sys
problems = [line for line in sys.stdin.read().splitlines() if line]
print(json.dumps({"passed": not problems, "failures": len(problems), "problems": problems}))
' > "$JSON_OUT"
fi

if [[ "$failures" -gt 0 ]]; then
  echo "Manifest validation FAILED with $failures problem(s)."
  exit 1
fi
echo "Manifest validation passed."

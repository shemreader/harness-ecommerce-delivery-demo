#!/usr/bin/env bash
# Build both Kustomize overlays locally and check the security settings in the output.
# Does not contact any cluster.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl is required for 'kubectl kustomize'." >&2
  exit 2
fi

ALLOWED_NAMESPACES="ecommerce-staging ecommerce-production-sim"
failures=0

for overlay in staging production-sim; do
  echo "== kustomize build overlays/${overlay}"
  rendered="$(mktemp)"
  kubectl kustomize "deploy/kubernetes/overlays/${overlay}" > "$rendered"

  # Namespace must be one of the two allowed demo namespaces.
  ns_seen="$(awk '/^  namespace:/ {print $2}' "$rendered" | sort -u)"
  for ns in $ns_seen; do
    case " $ALLOWED_NAMESPACES " in
      *" $ns "*) echo "   namespace ok: $ns" ;;
      *) echo "   FAIL: namespace not in allowlist: $ns"; failures=$((failures + 1)) ;;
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
      echo "   FAIL: missing: $check"
      failures=$((failures + 1))
    fi
  done

  # Kinds that must never appear in the demo manifests.
  for forbidden in "kind: ClusterRole" "kind: ClusterRoleBinding" "kind: Ingress" "privileged: true" "hostNetwork: true" "hostPath:"; do
    if grep -qF -- "$forbidden" "$rendered"; then
      echo "   FAIL: forbidden setting found: $forbidden"
      failures=$((failures + 1))
    fi
  done

  rm -f "$rendered"
done

if [[ "$failures" -gt 0 ]]; then
  echo "Manifest validation FAILED with $failures problem(s)."
  exit 1
fi
echo "Manifest validation passed."

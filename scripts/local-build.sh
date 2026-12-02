#!/usr/bin/env bash
# Build the container image locally. The test stage runs the suite on Python 3.12.
# Usage: scripts/local-build.sh [tag]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

TAG="${1:-local}"
IMAGE="${IMAGE:-ecommerce-api}"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker is not available on this machine. Container build cannot run here." >&2
  exit 2
fi

echo "== building test stage (Python 3.12 + pytest coverage gate)"
docker build --target test -t "${IMAGE}:test" .

echo "== building runtime image ${IMAGE}:${TAG}"
docker build --target runtime -t "${IMAGE}:${TAG}" .

echo "Built ${IMAGE}:${TAG}"

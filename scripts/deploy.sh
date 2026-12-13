#!/usr/bin/env bash
set -euo pipefail
image=${1:?Usage: scripts/deploy.sh IMAGE [NAMESPACE]}
namespace=${2:-wisecow}
root=$(cd "$(dirname "$0")/.." && pwd)
kubectl -n "$namespace" get secret wisecow-tls >/dev/null
kubectl -n "$namespace" apply -f "$root/k8s/service.yaml"
kubectl set image -f "$root/k8s/deployment.yaml" "wisecow=$image" --local -o yaml \
  | kubectl -n "$namespace" apply -f -
kubectl -n "$namespace" rollout status deployment/wisecow --timeout=180s

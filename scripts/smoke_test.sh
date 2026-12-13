#!/usr/bin/env bash
set -euo pipefail
url=${1:-https://localhost:8443}
ca=${2:-.tls/tls.crt}
body=$(mktemp)
trap 'rm -f "$body"' EXIT
curl --fail --silent --show-error --retry 10 --retry-connrefused --retry-delay 1 --max-time 10 --cacert "$ca" "$url/healthz" | grep -qx ok
curl --fail --silent --show-error --max-time 10 --cacert "$ca" "$url/readyz" | grep -qx ready
curl --fail --silent --show-error --max-time 10 --cacert "$ca" "$url/" > "$body"
grep -q '<pre>' "$body"
grep -q 'Wisecow' "$body"
status=$(curl --silent --show-error --max-time 10 --cacert "$ca" -o /dev/null -w '%{http_code}' "$url/not-found")
[[ "$status" == 404 ]]
# Plain HTTP should not succeed on the TLS port.
if curl --fail --silent --max-time 3 "${url/https:/http:}/healthz" >/dev/null 2>&1; then
  echo 'FAIL: plaintext HTTP succeeded on the TLS endpoint' >&2; exit 1
fi
printf 'PASS: trusted TLS, liveness, readiness, cow response, 404 and plaintext rejection\n'

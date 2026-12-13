#!/usr/bin/env bash
set -euo pipefail
umask 077
out=${1:-.tls}
mkdir -p "$out"
# A short-lived self-signed certificate for local QA; use a trusted issuer in production.
openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 30 \
  -keyout "$out/tls.key" -out "$out/tls.crt" -subj '/CN=wisecow.local' \
  -addext 'subjectAltName=DNS:wisecow.local,DNS:localhost,DNS:wisecow,DNS:wisecow.wisecow.svc,DNS:wisecow.wisecow.svc.cluster.local,IP:127.0.0.1' \
  -addext 'extendedKeyUsage=serverAuth'
printf 'Created local certificate in %s (never commit the private key).\n' "$out"

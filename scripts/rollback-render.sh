#!/bin/sh
set -eu

if [ "$#" -ne 2 ] || [ -z "${RENDER_API_KEY:-}" ]; then
  echo "Usage: RENDER_API_KEY=... sh scripts/rollback-render.sh SERVICE_ID DEPLOY_ID" >&2
  exit 2
fi

case "$1" in srv-*) ;; *) echo "Invalid service ID" >&2; exit 2 ;; esac
case "$2" in dep-*) ;; *) echo "Invalid deploy ID" >&2; exit 2 ;; esac

curl --fail-with-body --show-error --silent \
  -X POST "https://api.render.com/v1/services/$1/rollback" \
  -H "Authorization: Bearer $RENDER_API_KEY" \
  -H 'Content-Type: application/json' \
  -d "{\"deployId\":\"$2\"}"

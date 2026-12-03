#!/usr/bin/env bash
# Uploads one service to Railway and waits until that deployment is live or fails.
# Usage: railway-deploy.sh <service> [folder]   (folder: the service name by default)
# Needs RAILWAY_TOKEN and RAILWAY_CLI.
set -euo pipefail

service="$1"
folder="${2:-$1}"
wait_seconds="${WAIT_SECONDS:-15}"
railway() { npx --yes "$RAILWAY_CLI" "$@"; }
field() { sed -n "s/^$1: *//p" <<<"$2" | head -1; }
status_of() { railway service status --service "$service" 2>/dev/null || true; }

if [ -z "${RAILWAY_TOKEN:-}" ]; then
  echo "::error::RAILWAY_TOKEN is not set in the repository secrets"
  exit 1
fi

previous=$(field Deployment "$(status_of)")

# The logs of this repository are public: keep the environment's address out of them.
railway up "./$folder" --path-as-root --service "$service" --ci --message "${GITHUB_SHA:0:7}" 2>&1 \
  | sed -E 's#[a-z0-9-]+\.up\.railway\.app#<domain>#g'

for _ in $(seq 1 40); do
  report=$(status_of)
  if [ -n "$(field Deployment "$report")" ] && [ "$(field Deployment "$report")" != "$previous" ]; then
    status=$(field Status "$report")
    echo "$service: $status"
    case "$status" in
      SUCCESS) exit 0 ;;
      FAILED | CRASHED | REMOVED) echo "::error::$service deployment ended as $status"; exit 1 ;;
    esac
  else
    echo "$service: waiting for the new deployment"
  fi
  sleep "$wait_seconds"
done
echo "::error::$service did not finish deploying in time"
exit 1

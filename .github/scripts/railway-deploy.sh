#!/usr/bin/env bash
# Uploads one service folder to Railway and waits until the deployment is live or fails.
# Usage: railway-deploy.sh backend|frontend   (needs RAILWAY_TOKEN and RAILWAY_CLI)
set -euo pipefail

service="$1"
railway() { npx --yes "$RAILWAY_CLI" "$@"; }

if [ -z "${RAILWAY_TOKEN:-}" ]; then
  echo "::error::RAILWAY_TOKEN is not set in the repository secrets"
  exit 1
fi

# The logs of this repository are public: keep the environment's address out of them.
railway up "./$service" --path-as-root --service "$service" --ci --message "${GITHUB_SHA:0:7}" 2>&1 \
  | sed -E 's#[a-z0-9-]+\.up\.railway\.app#<domain>#g'

for _ in $(seq 1 40); do
  status=$(railway service status --service "$service" 2>/dev/null | sed -n 's/^Status: *//p' | head -1 || true)
  echo "$service: ${status:-unknown}"
  case "$status" in
    SUCCESS) exit 0 ;;
    FAILED | CRASHED | REMOVED) echo "::error::$service deployment ended as $status"; exit 1 ;;
  esac
  sleep 15
done
echo "::error::$service did not finish deploying in 10 minutes"
exit 1

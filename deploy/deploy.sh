#!/usr/bin/env bash
# Usage: deploy.sh          build and release a new version
#        deploy.sh rollback switch back to the other color
set -euo pipefail
cd "$(dirname "$0")/.."
DC="docker compose -f deploy/compose.yaml"
ACTIVE=deploy/nginx/active.conf

if grep -q orders-blue "$ACTIVE" 2>/dev/null; then new=green; else new=blue; fi

ready() {
  for _ in $(seq 20); do
    $DC exec -T "orders-$new" python -c "import urllib.request as u; u.urlopen('http://localhost:8000/readyz', timeout=5)" 2>/dev/null && return 0
    sleep 2
  done
  return 1
}

switch() {
  echo "upstream orders { server orders-$new:8000; }" > "$ACTIVE"
  $DC up -d --no-deps nginx
  sleep 1
  $DC exec -T nginx nginx -t
  $DC exec -T nginx nginx -s reload
  echo "traffic -> $new"
}

if [ "${1:-}" = "rollback" ]; then
  $DC up -d --no-deps "orders-$new"
  ready || { echo "orders-$new is not ready, rollback stopped"; exit 1; }
  switch
  docker tag "opspilot-orders:$new" opspilot-orders:local
  $DC up -d --no-deps --force-recreate worker
  exit 0
fi

docker tag "opspilot-orders:$new" "opspilot-orders:$new-prev" 2>/dev/null || true
docker build -t "opspilot-orders:$new" services/orders
$DC up -d --build --wait --remove-orphans postgres redis payment
MIGRATE_TAG=$new $DC run --rm migrate
$DC up -d --no-deps --force-recreate "orders-$new"

if ! ready; then
  echo "DEPLOY FAILED: orders-$new not ready, traffic unchanged"
  $DC logs --tail 20 "orders-$new"
  $DC stop "orders-$new"
  docker tag "opspilot-orders:$new-prev" "opspilot-orders:$new" 2>/dev/null || true
  exit 1
fi

switch
docker tag "opspilot-orders:$new" opspilot-orders:local
$DC up -d --no-deps --force-recreate worker

#!/bin/sh
# Start User, Item, Claim, and the frontend host.
# Safe to run again: a service that is already healthy is left alone.
set -eu
cd "$(dirname "$0")"
ROOT="$(pwd)"
mkdir -p "$ROOT/logs" "$ROOT/run"

if [ -f "$ROOT/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$ROOT/.env"
  set +a
fi

export JWT_SECRET="${JWT_SECRET:-dev-campus-lost-found-change-me}"
export SERVICE_API_KEY="${SERVICE_API_KEY:-dev-service-key}"
export USER_SERVICE_URL="${USER_SERVICE_URL:-http://127.0.0.1:8001}"
export ITEM_SERVICE_URL="${ITEM_SERVICE_URL:-http://127.0.0.1:8002}"
export CLAIM_SERVICE_URL="${CLAIM_SERVICE_URL:-http://127.0.0.1:8003}"
export ADMIN_PASSWORD="${ADMIN_PASSWORD:-admin123}"

healthy() {
  curl -sf -o /dev/null --max-time 1 "$1" || return 1
}

start_one() {
  name="$1"
  port="$2"
  appdir="$3"
  module="$4"
  health_url="$5"
  if healthy "$health_url"; then
    echo "$name already up on port $port"
    return 0
  fi
  echo "Starting $name on port $port"
  python3 -m uvicorn "$module" --host 0.0.0.0 --port "$port" --app-dir "$ROOT/$appdir" >> "$ROOT/logs/$name.log" 2>&1 &
  echo $! > "$ROOT/run/$name.pid"
}

start_one user 8001 services/user-service app.main:app http://127.0.0.1:8001/health
start_one item 8002 services/item-service app.main:app http://127.0.0.1:8002/health
start_one claim 8003 services/claim-service app.main:app http://127.0.0.1:8003/health
start_one frontend 8080 frontend server:app http://127.0.0.1:8080/

i=0
while [ "$i" -lt 50 ]; do
  if healthy http://127.0.0.1:8001/health \
    && healthy http://127.0.0.1:8002/health \
    && healthy http://127.0.0.1:8003/health \
    && healthy http://127.0.0.1:8080/; then
    echo "All services are up."
    echo "Frontend   http://127.0.0.1:8080"
    echo "User docs  http://127.0.0.1:8001/docs"
    echo "Item docs  http://127.0.0.1:8002/docs"
    echo "Claim docs http://127.0.0.1:8003/docs"
    exit 0
  fi
  i=$((i + 1))
  sleep 0.2
done

echo "Failed to start. Check logs/user.log logs/item.log logs/claim.log logs/frontend.log" >&2
exit 1

#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
PYTHON="$ROOT/services/api/venv/bin/python"

require_file() {
  if [[ ! -e "$1" ]]; then
    echo "[error] Missing $1"
    exit 1
  fi
}

command -v docker >/dev/null || { echo "[error] Docker is not installed."; exit 1; }
command -v npm >/dev/null || { echo "[error] Node.js/npm is not installed."; exit 1; }
docker info >/dev/null 2>&1 || { echo "[error] Docker is not running."; exit 1; }

require_file "$PYTHON"
require_file "$ROOT/.env"
require_file "$ROOT/apps/web/.env.local"
require_file "$ROOT/apps/partner/.env.local"
require_file "$ROOT/apps/web/node_modules"
require_file "$ROOT/apps/partner/node_modules"

echo "[start] Starting local Supabase..."
(cd "$ROOT" && npx --yes supabase start)

echo "[start] Starting Redis and RabbitMQ..."
docker compose -f "$ROOT/infra/docker-compose.yml" up -d

mkdir -p "$ROOT/logs" "$ROOT/.runtime"
PIDS=()

cleanup() {
  echo "[stop] Stopping application processes..."
  kill "${PIDS[@]}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[start] Launching API, portals, worker, and scheduler..."
(cd "$ROOT" && "$PYTHON" -m uvicorn services.api.main:app --host 0.0.0.0 --port 8000 --reload >logs/api.log 2>&1) &
PIDS=("$!")
(cd "$ROOT/apps/web" && npm run dev >"$ROOT/logs/student.log" 2>&1) & PIDS+=("$!")
(cd "$ROOT/apps/partner" && npm run dev >"$ROOT/logs/partner.log" 2>&1) & PIDS+=("$!")
(cd "$ROOT" && "$PYTHON" -m celery -A services.api.workers.celery_app:celery_app worker --loglevel=info >logs/worker.log 2>&1) & PIDS+=("$!")
(cd "$ROOT" && "$PYTHON" -m celery -A services.api.workers.celery_app:celery_app beat --loglevel=info --schedule=.runtime/celerybeat-schedule >logs/beat.log 2>&1) & PIDS+=("$!")

for _ in $(seq 1 45); do
  api=0; web=0; partner=0
  curl -fsS http://localhost:8000/health >/dev/null 2>&1 && api=1
  curl -fsS http://localhost:3000 >/dev/null 2>&1 && web=1
  curl -fsS http://localhost:3001 >/dev/null 2>&1 && partner=1
  [[ $api -eq 1 && $web -eq 1 && $partner -eq 1 ]] && break
  sleep 1
done

echo "[info] Student portal  http://localhost:3000"
echo "[info] Partner portal  http://localhost:3001"
echo "[info] API docs        http://localhost:8000/docs"
echo "[info] Supabase Studio http://localhost:54423"
echo "[info] RabbitMQ UI     http://localhost:15672"
echo "[info] Tailing logs; press Ctrl+C to stop application processes."
tail -f "$ROOT/logs/api.log" "$ROOT/logs/student.log" "$ROOT/logs/partner.log" "$ROOT/logs/worker.log" "$ROOT/logs/beat.log"

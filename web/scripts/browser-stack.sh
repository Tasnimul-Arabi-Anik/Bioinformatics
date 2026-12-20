#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export BIOWEB_PROJECTS_ROOT=/mnt/storage/projects/.bioresearch-smoke
export BIOWEB_TAIL_ORIGIN=http://127.0.0.1:3110
check_services() { docker compose -p bioresearch-browser "$@"; }
if [ "${1:-}" = stop ]; then
  docker rm -f bioresearch-browser-frontend bioresearch-browser-api
  check_services down --volumes --remove-orphans
  exit
fi
mkdir -p -m 700 "$BIOWEB_PROJECTS_ROOT"
check_services run --name bioresearch-browser-api -d api uvicorn main:app --host 127.0.0.1 --port 8110 --no-access-log
check_services up -d worker compute
check_services run --name bioresearch-browser-frontend -e PORT=3110 -e BIOWEB_BACKEND_PORT=8110 -d frontend
sleep 4
curl -fsS http://127.0.0.1:3110/api/health

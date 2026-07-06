#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SHARED_DB_ROOT="${SHARED_DB_ROOT:-/mnt/storage/db}"

need_cmd() {
  local cmd="$1"
  if command -v "$cmd" >/dev/null 2>&1; then
    printf 'OK\t%s\t%s\n' "$cmd" "$(command -v "$cmd")"
  else
    printf 'MISSING\t%s\tNA\n' "$cmd"
  fi
}

printf 'WGS_ROOT\t%s\n' "$ROOT"
printf 'SHARED_DB_ROOT\t%s\n' "$SHARED_DB_ROOT"
printf 'DATE_UTC\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"

printf '\n[commands]\n'
for cmd in nextflow docker conda python3 bash; do
  need_cmd "$cmd"
done

printf '\n[versions]\n'
nextflow -version 2>/dev/null | sed -n '1,8p' || true
docker --version 2>/dev/null || true
python3 --version

printf '\n[directories]\n'
for path in \
  "$ROOT/00_raw" \
  "$ROOT/01_metadata/_workspace_capabilities" \
  "$ROOT/02_samplesheets" \
  "$ROOT/03_databases" \
  "$ROOT/04_workflows/nextflow_home" \
  "$ROOT/05_configs" \
  "$ROOT/06_runs" \
  "$ROOT/07_results" \
  "$ROOT/08_reports" \
  "$ROOT/09_scripts" \
  "$ROOT/docs" \
  "$ROOT/templates" \
  "$SHARED_DB_ROOT"; do
  if [ -e "$path" ]; then
    printf 'OK\t%s\n' "$path"
  else
    printf 'MISSING\t%s\n' "$path"
  fi
done

printf '\n[shared_db_symlink]\n'
if [ -L "$ROOT/03_databases/shared_db" ]; then
  printf 'OK\t%s -> %s\n' "$ROOT/03_databases/shared_db" "$(readlink "$ROOT/03_databases/shared_db")"
else
  printf 'MISSING\t%s\n' "$ROOT/03_databases/shared_db"
fi

printf '\n[disk]\n'
df -h "$ROOT" "$SHARED_DB_ROOT" 2>/dev/null || true
du -sh "$ROOT" "$SHARED_DB_ROOT" 2>/dev/null || true

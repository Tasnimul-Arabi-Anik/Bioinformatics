#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SHARED_DB_ROOT="${SHARED_DB_ROOT:-/mnt/storage/db}"

check_cmd() {
  local cmd="$1"
  if command -v "$cmd" >/dev/null 2>&1; then
    printf 'OK\t%s\t%s\n' "$cmd" "$(command -v "$cmd")"
  else
    printf 'MISSING\t%s\tNA\n' "$cmd"
  fi
}

printf 'METAGENOME_ROOT\t%s\n' "$ROOT"
printf 'SHARED_DB_ROOT\t%s\n' "$SHARED_DB_ROOT"
printf 'DATE_UTC\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"

printf '\n[commands]\n'
for cmd in bash python3 nextflow docker conda nf-core shellcheck; do
  check_cmd "$cmd"
done

printf '\n[versions]\n'
nextflow -version 2>/dev/null | sed -n '1,8p' || true
docker --version 2>/dev/null || true
python3 --version

printf '\n[workspace_dirs]\n'
for path in \
  00_raw 01_metadata 02_samplesheets 03_databases 04_workflows 05_configs \
  06_runs 07_results 08_reports 09_scripts 10_logs docs templates; do
  if [ -e "$ROOT/$path" ]; then
    printf 'OK\t%s\n' "$ROOT/$path"
  else
    printf 'MISSING\t%s\n' "$ROOT/$path"
  fi
done

printf '\n[shared_db]\n'
if [ -d "$SHARED_DB_ROOT" ]; then
  printf 'OK\t%s\n' "$SHARED_DB_ROOT"
else
  printf 'MISSING\t%s\n' "$SHARED_DB_ROOT"
fi

printf '\n[disk]\n'
df -h "$ROOT" "$SHARED_DB_ROOT" 2>/dev/null || true
du -sh "$ROOT" "$SHARED_DB_ROOT" 2>/dev/null || true

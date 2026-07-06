#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: bash 09_scripts/01_init_workspace.sh [--project PROJECT] [--force]

Create standard metagenome workspace folders. With --project, also create
project folders and copy reusable templates without overwriting unless --force is used.
EOF
}

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT=""
FORCE="no"

while [ "$#" -gt 0 ]; do
  case "$1" in
    --project) PROJECT="${2:-}"; shift 2 ;;
    --force) FORCE="yes"; shift ;;
    --help|-h) usage; exit 0 ;;
    *) echo "ERROR: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

mkdir -p \
  "$ROOT/00_raw" "$ROOT/01_metadata" "$ROOT/02_samplesheets" "$ROOT/03_databases" \
  "$ROOT/04_workflows" "$ROOT/05_configs" "$ROOT/06_runs" "$ROOT/07_results" \
  "$ROOT/08_reports" "$ROOT/09_scripts" "$ROOT/10_logs" "$ROOT/docs" "$ROOT/templates"

copy_template() {
  local src="$1"
  local dst="$2"
  if [ -e "$dst" ] && [ "$FORCE" != "yes" ]; then
    printf 'KEEP\t%s\n' "$dst"
  else
    mkdir -p "$(dirname "$dst")"
    cp "$src" "$dst"
    printf 'WRITE\t%s\n' "$dst"
  fi
}

if [ -n "$PROJECT" ]; then
  case "$PROJECT" in
    *[!A-Za-z0-9._-]*|"")
      echo "ERROR: project may contain only letters, numbers, dot, underscore, and hyphen" >&2
      exit 2
      ;;
  esac
  mkdir -p \
    "$ROOT/00_raw/$PROJECT" \
    "$ROOT/01_metadata/$PROJECT" \
    "$ROOT/02_samplesheets/$PROJECT" \
    "$ROOT/06_runs/$PROJECT/commands" \
    "$ROOT/07_results/$PROJECT" \
    "$ROOT/08_reports/project_readiness/$PROJECT"

  copy_template "$ROOT/templates/master_metadata.csv" "$ROOT/01_metadata/$PROJECT/master_metadata.csv"
  copy_template "$ROOT/templates/project_route_decisions.tsv" "$ROOT/01_metadata/$PROJECT/project_route_decisions.tsv"
  copy_template "$ROOT/templates/database_decision_manifest.tsv" "$ROOT/01_metadata/$PROJECT/database_decision_manifest.tsv"
  copy_template "$ROOT/templates/project_methods_checklist.tsv" "$ROOT/01_metadata/$PROJECT/project_methods_checklist.tsv"
  copy_template "$ROOT/templates/project_run_manifest.tsv" "$ROOT/06_runs/$PROJECT/project_run_manifest.tsv"
fi

echo "Metagenome workspace initialized at $ROOT"

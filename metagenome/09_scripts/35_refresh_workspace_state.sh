#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage: bash 09_scripts/35_refresh_workspace_state.sh [--sequential]

Refresh non-destructive workspace state reports. Independent future-agent,
database, tool, metadata, MAG, and reproduction component audits run in parallel
by default, then the external phage status report, result/provenance inventory,
and comprehensive readiness roll-up are regenerated in dependency order.

Options:
  --sequential  Run component audits one at a time.
  -h, --help    Show this help.

This script does not launch nf-core workflows, download data, move files, delete
files, prune Docker images, or execute cleanup packets.
USAGE
}

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SEQUENTIAL=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        --sequential)
            SEQUENTIAL=true
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "ERROR: Unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
log_dir="$ROOT_DIR/10_logs/workspace_state_refresh/$timestamp"
mkdir -p "$log_dir"

echo "Workspace state refresh"
echo "Root: $ROOT_DIR"
echo "Log dir: $log_dir"
echo "Mode: $([[ "$SEQUENTIAL" == true ]] && echo sequential || echo parallel)"
echo

run_job() {
    local label="$1"
    shift
    local log_file="$log_dir/${label}.log"
    echo "[START] $label"
    (
        cd "$ROOT_DIR"
        printf 'Command:'
        printf ' %q' "$@"
        printf '\n\n'
        "$@"
    ) >"$log_file" 2>&1
    echo "[OK] $label -> $log_file"
}

labels=()
pids=()
run_parallel() {
    local label="$1"
    shift
    run_job "$label" "$@" &
    labels+=("$label")
    pids+=("$!")
}

component_jobs=(
    "future_agent_readiness|python3|09_scripts/40_audit_future_agent_readiness.py|--json"
    "shared_databases|python3|09_scripts/28_audit_shared_databases.py|--json"
    "iphop_staging|python3|09_scripts/36_audit_iphop_staging.py|--json"
    "work_cache|python3|09_scripts/29_audit_work_cache_references.py|--json"
    "pipeline_tools|python3|09_scripts/30_audit_pipeline_tool_readiness.py|--json"
    "database_symlink_plan|python3|09_scripts/31_plan_shared_database_symlink_cleanup.py|--json"
    "metadata_samplesheets|python3|09_scripts/34_audit_metadata_samplesheet_inventory.py|--json"
    "mag_candidates|python3|09_scripts/16_mag_candidate_audit.py|--json"
    "paper_reproduction|python3|09_scripts/07_paper_reproduction_audit.py|--json"
    "publication_registry|python3|09_scripts/11_publication_reproduction_registry.py|--json"
)

if [[ "$SEQUENTIAL" == true ]]; then
    for job in "${component_jobs[@]}"; do
        IFS='|' read -r label cmd arg1 arg2 arg3 <<<"$job"
        args=("$cmd" "$arg1")
        [[ -n "${arg2:-}" ]] && args+=("$arg2")
        [[ -n "${arg3:-}" ]] && args+=("$arg3")
        run_job "$label" "${args[@]}"
    done
else
    for job in "${component_jobs[@]}"; do
        IFS='|' read -r label cmd arg1 arg2 arg3 <<<"$job"
        args=("$cmd" "$arg1")
        [[ -n "${arg2:-}" ]] && args+=("$arg2")
        [[ -n "${arg3:-}" ]] && args+=("$arg3")
        run_parallel "$label" "${args[@]}"
    done

    failures=0
    for index in "${!pids[@]}"; do
        if wait "${pids[$index]}"; then
            :
        else
            echo "[FAIL] ${labels[$index]} -> $log_dir/${labels[$index]}.log" >&2
            failures=$((failures + 1))
        fi
    done
    if [[ "$failures" -gt 0 ]]; then
        echo "ERROR: $failures component audit(s) failed; not running comprehensive roll-up." >&2
        exit 1
    fi
fi

echo
run_job external_phage_status python3 09_scripts/37_write_external_phage_storage_status.py --json

echo
run_job result_provenance python3 09_scripts/32_audit_result_provenance_inventory.py --json

echo
run_job comprehensive_workspace_readiness python3 09_scripts/33_audit_comprehensive_workspace_readiness.py --json

echo
echo "Workspace state refresh complete."
echo "Review: 08_reports/workspace_consolidation/comprehensive_workspace_readiness.md"
echo "Logs: $log_dir"

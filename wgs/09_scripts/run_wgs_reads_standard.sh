#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: bash 09_scripts/run_wgs_reads_standard.sh --project PROJECT --samples bactopia_samples.fofn --outdir OUTDIR [-- extra Bactopia args]

Runs the standard bacterial WGS reads route through Bactopia.
EOF
}

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT=""
SAMPLES=""
OUTDIR=""
EXTRA_ARGS=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --project) PROJECT="${2:-}"; shift 2 ;;
    --input|--samples) SAMPLES="${2:-}"; shift 2 ;;
    --outdir) OUTDIR="${2:-}"; shift 2 ;;
    --help|-h) usage; exit 0 ;;
    --) shift; EXTRA_ARGS=("$@"); break ;;
    *) echo "ERROR: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -z "$PROJECT" ] || [ -z "$SAMPLES" ] || [ -z "$OUTDIR" ]; then
  echo "ERROR: --project, --samples, and --outdir are required" >&2
  exit 2
fi

mkdir -p "$ROOT/06_runs/$PROJECT/bactopia_reads" "$ROOT/08_reports/$PROJECT"
bash "$ROOT/09_scripts/run_bactopia.sh" --samples "$SAMPLES" --outdir "$OUTDIR" -- "${EXTRA_ARGS[@]}"
python3 "$ROOT/09_scripts/04_assert_wgs_run_outputs.py" --route bactopia --result-dir "$OUTDIR" --json-output "$ROOT/08_reports/$PROJECT/bactopia_reads_assertion.json"

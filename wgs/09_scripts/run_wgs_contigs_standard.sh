#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: bash 09_scripts/run_wgs_contigs_standard.sh --project PROJECT --assemblies wgs_assemblies.tsv --outdir OUTDIR [-- extra Bactopia args]

Runs the standard bacterial WGS contig route through Bactopia one assembly per sample.
EOF
}

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT=""
ASSEMBLIES=""
OUTDIR=""
EXTRA_ARGS=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --project) PROJECT="${2:-}"; shift 2 ;;
    --assemblies) ASSEMBLIES="${2:-}"; shift 2 ;;
    --outdir) OUTDIR="${2:-}"; shift 2 ;;
    --help|-h) usage; exit 0 ;;
    --) shift; EXTRA_ARGS=("$@"); break ;;
    *) echo "ERROR: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -z "$PROJECT" ] || [ -z "$ASSEMBLIES" ] || [ -z "$OUTDIR" ]; then
  echo "ERROR: --project, --assemblies, and --outdir are required" >&2
  exit 2
fi
if [ ! -f "$ASSEMBLIES" ]; then
  echo "ERROR: --assemblies does not exist: $ASSEMBLIES" >&2
  exit 2
fi

mkdir -p "$ROOT/06_runs/$PROJECT/bactopia_contigs" "$ROOT/08_reports/$PROJECT" "$OUTDIR"

tail -n +2 "$ASSEMBLIES" | while IFS=$'\t' read -r sample assembly _species _genome_size _notes; do
  if [ -z "${sample:-}" ]; then
    continue
  fi
  if [ ! -f "$assembly" ]; then
    echo "ERROR: assembly for sample $sample does not exist: $assembly" >&2
    exit 2
  fi
  sample_outdir="$OUTDIR/$sample"
  bash "$ROOT/09_scripts/run_bactopia.sh" --sample "$sample" --assembly "$assembly" --outdir "$sample_outdir" -- "${EXTRA_ARGS[@]}"
  python3 "$ROOT/09_scripts/04_assert_wgs_run_outputs.py" --route bactopia --result-dir "$sample_outdir" --json-output "$ROOT/08_reports/$PROJECT/bactopia_contigs_${sample}_assertion.json"
done

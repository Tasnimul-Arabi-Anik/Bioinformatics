#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: bash 09_scripts/run_bactmap.sh --input samplesheet.csv --reference reference.fasta --outdir OUTDIR [options] [-- extra args]

Options:
  --pipeline-version VERSION   Default: 1.0.0
  --profile PROFILE            Default: docker
  --nxf-ver VERSION            Default: 25.04.6 for nf-core/bactmap 1.0.0
  --dry-run                    Print command only
EOF
}

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INPUT=""
REFERENCE=""
OUTDIR=""
VERSION="1.0.0"
PROFILE="docker"
NXF_VERSION="${NXF_VER:-25.04.6}"
DRY_RUN="no"
EXTRA_ARGS=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --input) INPUT="${2:-}"; shift 2 ;;
    --reference) REFERENCE="${2:-}"; shift 2 ;;
    --outdir) OUTDIR="${2:-}"; shift 2 ;;
    --pipeline-version) VERSION="${2:-}"; shift 2 ;;
    --profile) PROFILE="${2:-}"; shift 2 ;;
    --nxf-ver) NXF_VERSION="${2:-}"; shift 2 ;;
    --dry-run) DRY_RUN="yes"; shift ;;
    --help|-h) usage; exit 0 ;;
    --) shift; EXTRA_ARGS=("$@"); break ;;
    *) echo "ERROR: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -z "$INPUT" ] || [ -z "$REFERENCE" ] || [ -z "$OUTDIR" ]; then
  echo "ERROR: --input, --reference, and --outdir are required" >&2
  exit 2
fi
if [ "$DRY_RUN" != "yes" ] && [ ! -f "$INPUT" ]; then
  echo "ERROR: --input does not exist: $INPUT" >&2
  exit 2
fi
if [ "$DRY_RUN" != "yes" ] && [ ! -f "$REFERENCE" ]; then
  echo "ERROR: --reference does not exist: $REFERENCE" >&2
  exit 2
fi

export NXF_HOME="${NXF_HOME:-$ROOT/04_workflows/nextflow_home}"
if [ -x "$ROOT/04_workflows/java17_env/bin/java" ]; then
  export JAVA_HOME="$ROOT/04_workflows/java17_env"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
export NXF_VER="$NXF_VERSION"
WORKDIR="$ROOT/04_workflows/work/bactmap"
LOGDIR="$ROOT/10_logs"
mkdir -p "$WORKDIR" "$LOGDIR" "$OUTDIR"

CMD=(nextflow run nf-core/bactmap -r "$VERSION" -profile "$PROFILE" -c "$ROOT/05_configs/nextflow_wgs_local.config" -work-dir "$WORKDIR" -resume --input "$INPUT" --reference "$REFERENCE" --outdir "$OUTDIR")
CMD+=("${EXTRA_ARGS[@]}")

printf '%q ' "${CMD[@]}"
printf '\n'
if [ "$DRY_RUN" = "yes" ]; then
  exit 0
fi

LOG="$LOGDIR/bactmap_$(date -u +%Y%m%d_%H%M%S).wrapper.log"
"${CMD[@]}" 2>&1 | tee "$LOG"

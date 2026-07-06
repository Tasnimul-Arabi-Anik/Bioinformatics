#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage:
  bash 09_scripts/run_taxprofiler.sh --samplesheet FILE --databases FILE --outdir DIR [options] [-- extra nf-core args]

Required:
  --samplesheet FILE       nf-core/taxprofiler samplesheet CSV
  --databases FILE         nf-core/taxprofiler database CSV
  --outdir DIR             Output directory inside this workspace

Options:
  --profile NAME           Nextflow profile, default: docker
  --pipeline-version VER   Optional nf-core/taxprofiler release passed with -r
  --max-workspace-gb N     Refuse to start if workspace usage is already >= N, default: 500
  -h, --help               Show help

Extra nf-core args after -- are passed directly to Nextflow, for example:
  -- --run_kraken2 --perform_shortread_qc
USAGE
}

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -x /usr/lib/jvm/java-21-openjdk-amd64/bin/java ]]; then
    export JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64
    export PATH="$JAVA_HOME/bin:$PATH"
elif [[ -x /usr/lib/jvm/java-17-openjdk-amd64/bin/java ]]; then
    export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
    export PATH="$JAVA_HOME/bin:$PATH"
fi

if [[ -f "$ROOT_DIR/05_configs/pipeline_versions.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$ROOT_DIR/05_configs/pipeline_versions.env"
    set +a
fi
export NXF_VER="${NXF_VER:-${NEXTFLOW_VERSION:-25.04.8}}"
PROFILE="docker"
MAX_WORKSPACE_GB="${METAGENOME_MAX_WORKSPACE_GB:-500}"
SAMPLESHEET=""
DATABASES=""
OUTDIR=""
PIPELINE_VERSION=""
EXTRA_ARGS=()

die() {
    echo "ERROR: $*" >&2
    exit 1
}

root_path() {
    case "$1" in
        /*) printf '%s\n' "$1" ;;
        *) printf '%s\n' "$ROOT_DIR/$1" ;;
    esac
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --samplesheet)
            SAMPLESHEET="$(root_path "$2")"
            shift 2
            ;;
        --databases)
            DATABASES="$(root_path "$2")"
            shift 2
            ;;
        --outdir)
            OUTDIR="$(root_path "$2")"
            shift 2
            ;;
        --profile)
            PROFILE="$2"
            shift 2
            ;;
        --pipeline-version)
            PIPELINE_VERSION="$2"
            shift 2
            ;;
        --max-workspace-gb)
            MAX_WORKSPACE_GB="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        --)
            shift
            EXTRA_ARGS=("$@")
            break
            ;;
        *)
            die "Unknown argument: $1"
            ;;
    esac
done

[[ -n "$SAMPLESHEET" ]] || die "--samplesheet is required"
[[ -n "$DATABASES" ]] || die "--databases is required"
[[ -n "$OUTDIR" ]] || die "--outdir is required"
[[ -f "$SAMPLESHEET" ]] || die "Samplesheet not found: $SAMPLESHEET"
[[ -f "$DATABASES" ]] || die "Database sheet not found: $DATABASES"
[[ "$OUTDIR" == "$ROOT_DIR/"* ]] || die "Output directory must be inside workspace: $ROOT_DIR"
command -v nextflow >/dev/null 2>&1 || die "nextflow not found"

workspace_gb="$(du -s -BG "$ROOT_DIR" | awk '{ gsub(/G/, "", $1); print $1 }')"
if [[ "$workspace_gb" =~ ^[0-9]+$ ]] && (( workspace_gb >= MAX_WORKSPACE_GB )); then
    die "Workspace is already ${workspace_gb} GB, at or above ${MAX_WORKSPACE_GB} GB"
fi

CONFIG="$ROOT_DIR/05_configs/local_docker.config"
if [[ "$PROFILE" == *apptainer* || "$PROFILE" == *singularity* ]]; then
    CONFIG="$ROOT_DIR/05_configs/local_apptainer.config"
fi

mkdir -p "$OUTDIR" "$ROOT_DIR/10_logs"
RUN_ID="$(basename "$OUTDIR")"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
LOG_PREFIX="taxprofiler_${RUN_ID}_${TIMESTAMP}"
export METAGENOME_WORKSPACE="$ROOT_DIR"
export METAGENOME_NF_LOG_PREFIX="$LOG_PREFIX"
export NXF_HOME="${NXF_HOME:-$ROOT_DIR/04_workflows/nextflow_home}"
mkdir -p "$NXF_HOME"

NF_LOG="$ROOT_DIR/10_logs/${LOG_PREFIX}.nextflow.log"
WRAPPER_LOG="$ROOT_DIR/10_logs/${LOG_PREFIX}.wrapper.log"

CMD=(nextflow -log "$NF_LOG" run nf-core/taxprofiler --input "$SAMPLESHEET" --databases "$DATABASES" --outdir "$OUTDIR" -profile "$PROFILE" -c "$CONFIG" -resume)
if [[ -n "$PIPELINE_VERSION" ]]; then
    CMD+=(-r "$PIPELINE_VERSION")
fi
CMD+=("${EXTRA_ARGS[@]}")

{
    echo "Workspace: $ROOT_DIR"
    echo "Workspace usage before run: ${workspace_gb} GB / ${MAX_WORKSPACE_GB} GB soft cap"
    printf 'Command:'
    printf ' %q' "${CMD[@]}"
    printf '\n'
} | tee "$WRAPPER_LOG"

"${CMD[@]}" 2>&1 | tee -a "$WRAPPER_LOG"


#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage:
  bash 09_scripts/run_ampliseq.sh --samplesheet FILE --outdir DIR [primer options] [options] [-- extra nf-core args]

Required:
  --samplesheet FILE       nf-core/ampliseq samplesheet TSV/CSV/YAML
  --outdir DIR             Output directory inside this workspace

Primer options:
  --fw-primer SEQ          Forward primer sequence
  --rv-primer SEQ          Reverse primer sequence
  --skip-cutadapt          Use when primers were already removed

Options:
  --metadata FILE          Optional ampliseq metadata TSV
  --profile NAME           Nextflow profile, default: docker
  --pipeline-version VER   Optional nf-core/ampliseq release passed with -r
  --max-workspace-gb N     Refuse to start if workspace usage is already >= N, default: 500
  -h, --help               Show help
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
METADATA=""
OUTDIR=""
FW_PRIMER=""
RV_PRIMER=""
SKIP_CUTADAPT=false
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
        --metadata)
            METADATA="$(root_path "$2")"
            shift 2
            ;;
        --outdir)
            OUTDIR="$(root_path "$2")"
            shift 2
            ;;
        --fw-primer)
            FW_PRIMER="$2"
            shift 2
            ;;
        --rv-primer)
            RV_PRIMER="$2"
            shift 2
            ;;
        --skip-cutadapt)
            SKIP_CUTADAPT=true
            shift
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
[[ -n "$OUTDIR" ]] || die "--outdir is required"
[[ -f "$SAMPLESHEET" ]] || die "Samplesheet not found: $SAMPLESHEET"
if [[ -n "$METADATA" ]]; then
    [[ -f "$METADATA" ]] || die "Metadata not found: $METADATA"
fi
if [[ "$SKIP_CUTADAPT" == false ]]; then
    [[ -n "$FW_PRIMER" && -n "$RV_PRIMER" ]] || die "Provide --fw-primer and --rv-primer, or use --skip-cutadapt"
fi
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
LOG_PREFIX="ampliseq_${RUN_ID}_${TIMESTAMP}"
export METAGENOME_WORKSPACE="$ROOT_DIR"
export METAGENOME_NF_LOG_PREFIX="$LOG_PREFIX"
export NXF_HOME="${NXF_HOME:-$ROOT_DIR/04_workflows/nextflow_home}"
mkdir -p "$NXF_HOME"

NF_LOG="$ROOT_DIR/10_logs/${LOG_PREFIX}.nextflow.log"
WRAPPER_LOG="$ROOT_DIR/10_logs/${LOG_PREFIX}.wrapper.log"

CMD=(nextflow -log "$NF_LOG" run nf-core/ampliseq --input "$SAMPLESHEET" --outdir "$OUTDIR" -profile "$PROFILE" -c "$CONFIG" -resume)
if [[ -n "$METADATA" ]]; then
    CMD+=(--metadata "$METADATA")
fi
if [[ "$SKIP_CUTADAPT" == true ]]; then
    CMD+=(--skip_cutadapt)
else
    CMD+=(--FW_primer "$FW_PRIMER" --RV_primer "$RV_PRIMER")
fi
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


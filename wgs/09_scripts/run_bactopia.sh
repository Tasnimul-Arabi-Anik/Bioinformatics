#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  bash 09_scripts/run_bactopia.sh --samples samples.fofn --outdir OUTDIR [options] [-- extra nextflow/pipeline args]
  bash 09_scripts/run_bactopia.sh --sample SAMPLE --assembly genome.fna --outdir OUTDIR [options] [-- extra args]
  bash 09_scripts/run_bactopia.sh --sample SAMPLE --r1 R1.fastq.gz --r2 R2.fastq.gz --outdir OUTDIR [options] [-- extra args]

Options:
  --pipeline-version VERSION   Default: v4.0.0
  --profile PROFILE            Default: docker
  --max-cpus N                 Default: 32
  --max-memory MEM             Default: 128.GB
  --dry-run                    Print command only
EOF
}

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SAMPLES=""
SAMPLE=""
ASSEMBLY=""
R1=""
R2=""
SE=""
ONT=""
OUTDIR=""
VERSION="v4.0.0"
PROFILE="docker"
MAX_CPUS="32"
MAX_MEMORY="128.GB"
DRY_RUN="no"
EXTRA_ARGS=()

while [ "$#" -gt 0 ]; do
  case "$1" in
    --input|--samples) SAMPLES="${2:-}"; shift 2 ;;
    --sample) SAMPLE="${2:-}"; shift 2 ;;
    --assembly) ASSEMBLY="${2:-}"; shift 2 ;;
    --r1) R1="${2:-}"; shift 2 ;;
    --r2) R2="${2:-}"; shift 2 ;;
    --se) SE="${2:-}"; shift 2 ;;
    --ont) ONT="${2:-}"; shift 2 ;;
    --outdir) OUTDIR="${2:-}"; shift 2 ;;
    --pipeline-version) VERSION="${2:-}"; shift 2 ;;
    --profile) PROFILE="${2:-}"; shift 2 ;;
    --max-cpus) MAX_CPUS="${2:-}"; shift 2 ;;
    --max-memory) MAX_MEMORY="${2:-}"; shift 2 ;;
    --dry-run) DRY_RUN="yes"; shift ;;
    --help|-h) usage; exit 0 ;;
    --) shift; EXTRA_ARGS=("$@"); break ;;
    *) echo "ERROR: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -z "$OUTDIR" ]; then
  echo "ERROR: --outdir is required" >&2
  exit 2
fi
if [ "$DRY_RUN" != "yes" ] && [ -n "$SAMPLES" ] && [ ! -f "$SAMPLES" ]; then
  echo "ERROR: --samples does not exist: $SAMPLES" >&2
  exit 2
fi
if [ "$DRY_RUN" != "yes" ] && [ -n "$ASSEMBLY" ] && [ ! -f "$ASSEMBLY" ]; then
  echo "ERROR: --assembly does not exist: $ASSEMBLY" >&2
  exit 2
fi
for pair in "R1:$R1" "R2:$R2" "SE:$SE" "ONT:$ONT"; do
  label="${pair%%:*}"
  value="${pair#*:}"
  if [ "$DRY_RUN" != "yes" ] && [ -n "$value" ] && [ ! -f "$value" ]; then
    echo "ERROR: --${label,,} does not exist: $value" >&2
    exit 2
  fi
done
if [ -z "$SAMPLES" ] && [ -z "$SAMPLE" ]; then
  echo "ERROR: provide --samples or --sample with --assembly/--r1/--r2/--se/--ont" >&2
  exit 2
fi
if [ -z "$SAMPLES" ] && [ -n "$R1" ] && [ -z "$R2" ]; then
  echo "ERROR: --r1 requires --r2" >&2
  exit 2
fi
if [ -z "$SAMPLES" ] && [ -n "$R2" ] && [ -z "$R1" ]; then
  echo "ERROR: --r2 requires --r1" >&2
  exit 2
fi
if [ -z "$SAMPLES" ] && [ -z "$ASSEMBLY" ] && [ -z "$R1" ] && [ -z "$SE" ] && [ -z "$ONT" ]; then
  echo "ERROR: --sample requires at least one of --assembly, --r1/--r2, --se, or --ont" >&2
  exit 2
fi

export NXF_HOME="${NXF_HOME:-$ROOT/04_workflows/nextflow_home}"
if [ -x "$ROOT/04_workflows/java17_env/bin/java" ]; then
  export JAVA_HOME="$ROOT/04_workflows/java17_env"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
export NXF_VER="${NXF_VER:-26.04.4}"
WORKDIR="$ROOT/04_workflows/work/bactopia"
DATASETS_CACHE="${BACTOPIA_DATASETS_CACHE:-/mnt/storage/db/bactopia/datasets}"
LOGDIR="$ROOT/10_logs"
mkdir -p "$WORKDIR" "$LOGDIR" "$OUTDIR" "$DATASETS_CACHE"

CMD=(nextflow run bactopia/bactopia -r "$VERSION" -profile "$PROFILE" -c "$ROOT/05_configs/nextflow_wgs_local.config" -work-dir "$WORKDIR" -resume --outdir "$OUTDIR" --datasets_cache "$DATASETS_CACHE" --max_cpus "$MAX_CPUS" --max_memory "$MAX_MEMORY")
if [ -n "$SAMPLES" ]; then
  CMD+=(--samples "$SAMPLES")
else
  CMD+=(--sample "$SAMPLE")
  [ -n "$ASSEMBLY" ] && CMD+=(--assembly "$ASSEMBLY")
  [ -n "$R1" ] && CMD+=(--r1 "$R1" --r2 "$R2")
  [ -n "$SE" ] && CMD+=(--se "$SE")
  [ -n "$ONT" ] && CMD+=(--ont "$ONT")
fi
CMD+=("${EXTRA_ARGS[@]}")

printf '%q ' "${CMD[@]}"
printf '\n'
if [ "$DRY_RUN" = "yes" ]; then
  exit 0
fi

LOG="$LOGDIR/bactopia_$(date -u +%Y%m%d_%H%M%S).wrapper.log"
"${CMD[@]}" 2>&1 | tee "$LOG"

#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  bash 06_runs/_validation/commands/40_bactopia_snippy_cohort_test.sh [--force] [--dry-run]

Stages Bactopia's official small Snippy fixture and runs Bactopia v4.0.0
with the snippy tool to validate multi-sample SNP distances and IQ-TREE output.

Outputs:
  07_results/_validation/bactopia_snippy_cohort/input
  07_results/_validation/bactopia_snippy_cohort/results
  10_logs/bactopia_snippy_cohort_<UTC>.log
EOF
}

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
FORCE="no"
DRY_RUN="no"

while [ "$#" -gt 0 ]; do
  case "$1" in
    --force) FORCE="yes"; shift ;;
    --dry-run) DRY_RUN="yes"; shift ;;
    --help|-h) usage; exit 0 ;;
    *) echo "ERROR: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

export NXF_HOME="${NXF_HOME:-$ROOT/04_workflows/nextflow_home}"
if [ -x "$ROOT/04_workflows/java17_env/bin/java" ]; then
  export JAVA_HOME="$ROOT/04_workflows/java17_env"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
export NXF_VER="${NXF_VER:-26.04.4}"
export BACTOPIA_CACHEDIR="${BACTOPIA_CACHEDIR:-$ROOT/04_workflows/bactopia_cache}"
export NXF_OFFLINE="${NXF_OFFLINE:-true}"

BASE_URL="https://raw.githubusercontent.com/bactopia/bactopia-tests/main"
VALIDATION_DIR="$ROOT/07_results/_validation/bactopia_snippy_cohort"
INPUT_DIR="$VALIDATION_DIR/input"
OUTDIR="$VALIDATION_DIR/results"
WORKDIR="$ROOT/04_workflows/work/bactopia_snippy_cohort"
LOG_DIR="$ROOT/10_logs"
REFERENCE="$INPUT_DIR/datasets/generic/GCF_000292685.gbk"
WORKFLOW_PATH="$ROOT/04_workflows/nextflow_home/assets/bactopia/bactopia/workflows/bactopia-tools/snippy"

FILES=(
  "datasets/generic/GCF_000292685.gbk|800228"
  "species/mixed/reads/ERR1438863/main/gather/ERR1438863-meta.tsv|148"
  "species/mixed/reads/ERR1438863/main/qc/ERR1438863_R1.fastq.gz|1833018"
  "species/mixed/reads/ERR1438863/main/qc/ERR1438863_R2.fastq.gz|1912120"
  "species/mixed/reads/ERR6005894/main/gather/ERR6005894-meta.tsv|144"
  "species/mixed/reads/ERR6005894/main/qc/ERR6005894_R1.fastq.gz|2286000"
  "species/mixed/reads/ERR6005894/main/qc/ERR6005894_R2.fastq.gz|2157411"
  "species/mixed/reads/ERR6005894SE/main/gather/ERR6005894SE-meta.tsv|147"
  "species/mixed/reads/ERR6005894SE/main/qc/ERR6005894SE_SE.fastq.gz|4443411"
  "species/mixed/reads/SRR2838702/main/gather/SRR2838702-meta.tsv|131"
  "species/mixed/reads/SRR2838702/main/qc/SRR2838702_R1.fastq.gz|7866694"
  "species/mixed/reads/SRR2838702/main/qc/SRR2838702_R2.fastq.gz|8093833"
  "species/mixed/reads/SRR2838702SE/main/gather/SRR2838702SE-meta.tsv|130"
  "species/mixed/reads/SRR2838702SE/main/qc/SRR2838702SE_SE.fastq.gz|15960527"
  "species/mixed/reads/SRR2838702SE_2/main/gather/SRR2838702SE_2-meta.tsv|130"
  "species/mixed/reads/SRR2838702SE_2/main/qc/SRR2838702SE_2_SE.fastq.gz|15960527"
  "species/mixed/reads/SRR2838702_2/main/gather/SRR2838702_2-meta.tsv|133"
  "species/mixed/reads/SRR2838702_2/main/qc/SRR2838702_2_R1.fastq.gz|7866694"
  "species/mixed/reads/SRR2838702_2/main/qc/SRR2838702_2_R2.fastq.gz|8093833"
)

mkdir -p "$INPUT_DIR" "$OUTDIR" "$WORKDIR" "$LOG_DIR" "$BACTOPIA_CACHEDIR"

if [ "$FORCE" != "yes" ] && find "$OUTDIR" -mindepth 1 -print -quit | grep -q .; then
  echo "ERROR: output directory is not empty: $OUTDIR" >&2
  echo "Use --force to let Bactopia overwrite generated validation outputs." >&2
  exit 2
fi

download_if_missing() {
  local url="$1"
  local out="$2"
  local expected_bytes="$3"
  local observed_bytes
  if [ ! -s "$out" ]; then
    mkdir -p "$(dirname "$out")"
    curl -fL --retry 5 --retry-delay 5 -o "$out.tmp" "$url"
    mv "$out.tmp" "$out"
  fi
  observed_bytes="$(wc -c < "$out" | tr -d ' ')"
  if [ "$observed_bytes" != "$expected_bytes" ]; then
    echo "ERROR: size mismatch for $out: expected $expected_bytes, observed $observed_bytes" >&2
    exit 1
  fi
}

SOURCES_TMP="$INPUT_DIR/sources.tsv.tmp"
{
  printf 'relative_path\turl\texpected_bytes\n'
  for entry in "${FILES[@]}"; do
    rel="${entry%%|*}"
    expected="${entry#*|}"
    url="$BASE_URL/$rel"
    download_if_missing "$url" "$INPUT_DIR/$rel" "$expected"
    printf '%s\t%s\t%s\n' "$rel" "$url" "$expected"
  done
} > "$SOURCES_TMP"
mv "$SOURCES_TMP" "$INPUT_DIR/sources.tsv"

cat > "$INPUT_DIR/provenance.tsv.tmp" <<EOF
field	value
source_repository	https://github.com/bactopia/bactopia-tests
source_branch	main
source_license	MIT
source_updated_utc	2026-04-29T19:42:48Z
validation_question	technical multi-sample SNP distance and phylogeny route validation
compressed_input_bytes	77275259
workflow	bactopia/bactopia
workflow_version	v4.0.0
workflow_tool	snippy
workflow_path	$WORKFLOW_PATH
reference	$REFERENCE
limitations	Technical fixture validation only; not a same-species biological outbreak threshold validation.
EOF
mv "$INPUT_DIR/provenance.tsv.tmp" "$INPUT_DIR/provenance.tsv"

(
  cd "$INPUT_DIR"
  find datasets species -type f -print | sort | xargs sha256sum
  sha256sum sources.tsv provenance.tsv
) > "$INPUT_DIR/checksums.sha256"

CMD=(
  nextflow run "$WORKFLOW_PATH"
  -profile docker
  -c "$ROOT/05_configs/nextflow_wgs_local.config"
  -work-dir "$WORKDIR"
  -resume
  --bactopia "$INPUT_DIR/species/mixed/reads"
  --reference "$REFERENCE"
  --outdir "$OUTDIR"
  --max_cpus 32
  --max_memory 128.GB
  --snippy_mincov 1
  --snippy_minqual 1
  --snippy_basequal 1
  --snippy_mapqual 1
  --snippy_maxsoft 1
  --skip_recombination
)
if [ "$FORCE" = "yes" ]; then
  CMD+=(--force)
fi

printf '%q ' "${CMD[@]}"
printf '\n'
if [ "$DRY_RUN" = "yes" ]; then
  exit 0
fi

"${CMD[@]}" 2>&1 | tee "$LOG_DIR/bactopia_snippy_cohort_$(date -u +%Y%m%d_%H%M%S).log"

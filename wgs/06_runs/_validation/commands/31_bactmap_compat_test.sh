#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
export NXF_HOME="${NXF_HOME:-$ROOT/04_workflows/nextflow_home}"
if [ -x "$ROOT/04_workflows/java17_env/bin/java" ]; then
  export JAVA_HOME="$ROOT/04_workflows/java17_env"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
# nf-core/bactmap 1.0.0 does not parse under Nextflow 26.04.4 on this
# workstation. Use the newest confirmed compatible runtime for this route.
export NXF_VER="${NXF_VER:-25.04.6}"

INPUT_DIR="$ROOT/07_results/_validation/bactmap_compat_single/inputs"
OUTDIR="$ROOT/07_results/_validation/bactmap_compat_single/results"
WORKDIR="$ROOT/04_workflows/work/bactmap_compat_single"
LOG_DIR="$ROOT/10_logs"
BASE_URL="https://raw.githubusercontent.com/nf-core/test-datasets/modules/data/genomics/prokaryotes/bacteroides_fragilis"

mkdir -p "$INPUT_DIR" "$OUTDIR" "$WORKDIR" "$LOG_DIR"

download_if_missing() {
  local url="$1"
  local out="$2"
  if [ ! -s "$out" ]; then
    curl -fL --retry 5 --retry-delay 5 -o "$out" "$url"
  fi
}

download_if_missing "$BASE_URL/genome/genome.fna.gz" "$INPUT_DIR/genome.fna.gz"
for read in test1_1.fastq.gz test1_2.fastq.gz; do
  download_if_missing "$BASE_URL/illumina/fastq/$read" "$INPUT_DIR/$read"
done

if [ ! -s "$INPUT_DIR/genome.fna" ]; then
  gzip -cd "$INPUT_DIR/genome.fna.gz" > "$INPUT_DIR/genome.fna.tmp"
  mv "$INPUT_DIR/genome.fna.tmp" "$INPUT_DIR/genome.fna"
fi

cat > "$INPUT_DIR/samplesheet.csv.tmp" <<EOF
sample,fastq_1,fastq_2
test1,$INPUT_DIR/test1_1.fastq.gz,$INPUT_DIR/test1_2.fastq.gz
EOF
mv "$INPUT_DIR/samplesheet.csv.tmp" "$INPUT_DIR/samplesheet.csv"

cat > "$INPUT_DIR/sources.tsv.tmp" <<EOF
file	url
genome.fna.gz	$BASE_URL/genome/genome.fna.gz
test1_1.fastq.gz	$BASE_URL/illumina/fastq/test1_1.fastq.gz
test1_2.fastq.gz	$BASE_URL/illumina/fastq/test1_2.fastq.gz
EOF
mv "$INPUT_DIR/sources.tsv.tmp" "$INPUT_DIR/sources.tsv"

(
  cd "$INPUT_DIR"
  sha256sum genome.fna.gz genome.fna test1_1.fastq.gz test1_2.fastq.gz samplesheet.csv sources.tsv
) > "$INPUT_DIR/checksums.sha256"

nextflow run nf-core/bactmap \
  -r 1.0.0 \
  -profile docker \
  -c "$ROOT/05_configs/nextflow_wgs_local.config" \
  -work-dir "$WORKDIR" \
  -resume \
  --input "$INPUT_DIR/samplesheet.csv" \
  --reference "$INPUT_DIR/genome.fna" \
  --outdir "$OUTDIR" \
  2>&1 | tee "$LOG_DIR/bactmap_compat_single_$(date -u +%Y%m%d_%H%M%S).log"

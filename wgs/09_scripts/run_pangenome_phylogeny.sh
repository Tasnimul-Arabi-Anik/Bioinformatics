#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  run_pangenome_phylogeny.sh --project PROJECT --gff-dir DIR [options]

Required:
  --project NAME          Project name used under 07_results/<project>/pangenome_phylogeny
  --gff-dir DIR           Directory containing same-species GFF/GFF3 files

Options:
  --metadata FILE         FetchM/FetchM2 metadata file, e.g. ncbi_clean.csv or ncbi_dataset_updated.tsv
  --outdir DIR            Output directory [07_results/<project>/pangenome_phylogeny/run_YYYYMMDD_HHMMSS]
  --threads N             Threads [24]
  --mode MODE             panaroo or panaroo_roary [panaroo]
  --bootstrap N           IQ-TREE UFBoot/SH-aLRT replicates [1000]
  --clean-mode MODE       Panaroo clean mode [strict]
  --force                 Allow reuse/overwrite of existing outdir
  --skip-figures          Do not generate manuscript-style figures

Notes:
  - Panaroo is the primary route. Roary is optional and runs only if available on PATH.
  - Strict core SNP alignment is extracted with a bundled Python script, so snp-sites is not required.
  - The wrapper prefers /home/ai-pc/miniconda3/envs/panaroo_env when present.
EOF
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -d "$SCRIPT_DIR/../04_workflows" ]]; then
  ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
else
  ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
fi
WORKFLOW_DIR="$ROOT/04_workflows/pangenome_phylogeny"
PROJECT=""
GFF_DIR=""
METADATA=""
OUTDIR=""
THREADS="${THREADS:-24}"
MODE="panaroo"
BOOTSTRAP="1000"
CLEAN_MODE="strict"
FORCE=0
SKIP_FIGURES=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project) PROJECT="$2"; shift 2 ;;
    --gff-dir) GFF_DIR="$2"; shift 2 ;;
    --metadata) METADATA="$2"; shift 2 ;;
    --outdir) OUTDIR="$2"; shift 2 ;;
    --threads) THREADS="$2"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    --bootstrap) BOOTSTRAP="$2"; shift 2 ;;
    --clean-mode) CLEAN_MODE="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --skip-figures) SKIP_FIGURES=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage; exit 2 ;;
  esac
done

if [[ -z "$PROJECT" || -z "$GFF_DIR" ]]; then
  usage >&2
  exit 2
fi
if [[ "$MODE" != "panaroo" && "$MODE" != "panaroo_roary" ]]; then
  echo "--mode must be panaroo or panaroo_roary" >&2
  exit 2
fi

GFF_DIR="$(readlink -f "$GFF_DIR")"
if [[ ! -d "$GFF_DIR" ]]; then
  echo "Missing --gff-dir: $GFF_DIR" >&2
  exit 1
fi
if [[ -n "$METADATA" ]]; then
  METADATA="$(readlink -f "$METADATA")"
  if [[ ! -s "$METADATA" ]]; then
    echo "Missing --metadata file: $METADATA" >&2
    exit 1
  fi
fi
if [[ -z "$OUTDIR" ]]; then
  OUTDIR="$ROOT/07_results/$PROJECT/pangenome_phylogeny/run_$(date +%Y%m%d_%H%M%S)"
fi
OUTDIR="$(readlink -m "$OUTDIR")"
if [[ -e "$OUTDIR" && "$FORCE" -ne 1 ]]; then
  echo "Output directory exists. Use --force to reuse it: $OUTDIR" >&2
  exit 1
fi

KNOWN_PANAROO_ENV="/home/ai-pc/miniconda3/envs/panaroo_env"
if [[ -d "$KNOWN_PANAROO_ENV/bin" ]]; then
  export PATH="$KNOWN_PANAROO_ENV/bin:$PATH"
fi

if ! command -v panaroo >/dev/null 2>&1; then
  echo "panaroo is not on PATH." >&2
  echo "Create/activate the route environment first:" >&2
  echo "  mamba env create -f $WORKFLOW_DIR/envs/pangenome_phylogeny.yml" >&2
  echo "  conda activate pangenome_phylogeny" >&2
  exit 1
fi
if command -v iqtree2 >/dev/null 2>&1; then
  IQTREE="iqtree2"
elif command -v iqtree >/dev/null 2>&1; then
  IQTREE="iqtree"
else
  echo "Neither iqtree2 nor iqtree is on PATH." >&2
  exit 1
fi
if ! command -v python >/dev/null 2>&1; then
  echo "python is not on PATH." >&2
  exit 1
fi

mapfile -t GFF_FILES < <(find "$GFF_DIR" -maxdepth 1 -type f \( -name '*.gff' -o -name '*.gff3' \) | sort)
if [[ "${#GFF_FILES[@]}" -lt 2 ]]; then
  echo "Need at least two GFF/GFF3 files in $GFF_DIR; found ${#GFF_FILES[@]}" >&2
  exit 1
fi

mkdir -p "$OUTDIR"/{inputs,logs,panaroo,iqtree,figures,tables,run_manifest}
{
  echo "project=$PROJECT"
  echo "started=$(date -Is)"
  echo "root=$ROOT"
  echo "workflow_dir=$WORKFLOW_DIR"
  echo "gff_dir=$GFF_DIR"
  echo "metadata=$METADATA"
  echo "outdir=$OUTDIR"
  echo "threads=$THREADS"
  echo "mode=$MODE"
  echo "bootstrap=$BOOTSTRAP"
  echo "clean_mode=$CLEAN_MODE"
  echo "gff_count=${#GFF_FILES[@]}"
} | tee "$OUTDIR/run_manifest/run_parameters.txt"

printf "%s\n" "${GFF_FILES[@]}" > "$OUTDIR/inputs/gff_files.txt"
if [[ -n "$METADATA" ]]; then
  METADATA_BASENAME="$(basename "$METADATA")"
  cp -f "$METADATA" "$OUTDIR/inputs/metadata_original_${METADATA_BASENAME}"
  python "$WORKFLOW_DIR/scripts/prepare_labels_from_fetchm.py" \
    --metadata "$METADATA" \
    --output "$OUTDIR/tables/labels_from_fetchm.tsv"
fi

{
  echo "Tool versions:"
  echo -n "panaroo: "; panaroo --version 2>&1 || true
  echo -n "iqtree: "; "$IQTREE" --version 2>&1 | head -n 1 || true
  echo -n "python: "; python --version 2>&1 || true
  echo -n "roary: "; if command -v roary >/dev/null 2>&1; then roary --version 2>&1 || true; else echo "not found"; fi
} | tee "$OUTDIR/run_manifest/tool_versions.txt"

echo "Running Panaroo..."
panaroo \
  -i "${GFF_FILES[@]}" \
  -o "$OUTDIR/panaroo" \
  --clean-mode "$CLEAN_MODE" \
  -a core \
  --aligner mafft \
  -t "$THREADS" \
  > "$OUTDIR/logs/01_panaroo.stdout.log" \
  2> "$OUTDIR/logs/01_panaroo.stderr.log"

CORE_ALN="$OUTDIR/panaroo/core_gene_alignment.aln"
if [[ ! -s "$CORE_ALN" ]]; then
  echo "Panaroo did not produce core_gene_alignment.aln" >&2
  exit 1
fi

SNP_ALN="$OUTDIR/panaroo/core_gene_alignment.strict_snps.aln"
echo "Extracting strict core SNP alignment..."
python "$WORKFLOW_DIR/scripts/extract_core_snps.py" \
  --input "$CORE_ALN" \
  --output "$SNP_ALN" \
  --report "$OUTDIR/tables/core_snp_alignment_summary.tsv" \
  > "$OUTDIR/logs/02_extract_core_snps.stdout.log" \
  2> "$OUTDIR/logs/02_extract_core_snps.stderr.log" || {
    echo "SNP extraction did not find usable SNP sites; continuing with core tree only." | tee -a "$OUTDIR/logs/02_extract_core_snps.stderr.log"
  }

run_iqtree() {
  local aln="$1"
  local prefix="$2"
  local model="$3"
  local stdout_log="$4"
  local stderr_log="$5"
  local thread_flag="-T"
  local prefix_flag="--prefix"
  local alrt_flag="--alrt"
  if "$IQTREE" -h 2>&1 | grep -q -- "-nt "; then
    thread_flag="-nt"
  fi
  if ! "$IQTREE" -h 2>&1 | grep -q -- "--prefix"; then
    prefix_flag="-pre"
  fi
  if ! "$IQTREE" -h 2>&1 | grep -q -- "--alrt"; then
    alrt_flag="-alrt"
  fi
  "$IQTREE" \
    -s "$aln" \
    -m "$model" \
    -B "$BOOTSTRAP" \
    "$alrt_flag" "$BOOTSTRAP" \
    "$thread_flag" AUTO \
    "$prefix_flag" "$prefix" \
    > "$stdout_log" \
    2> "$stderr_log"
}

echo "Running IQ-TREE on Panaroo core alignment..."
run_iqtree "$CORE_ALN" "$OUTDIR/iqtree/panaroo_core" "MFP" \
  "$OUTDIR/logs/03_iqtree_panaroo_core.stdout.log" \
  "$OUTDIR/logs/03_iqtree_panaroo_core.stderr.log"

if [[ -s "$SNP_ALN" ]]; then
  echo "Running IQ-TREE on strict core-SNP alignment..."
  run_iqtree "$SNP_ALN" "$OUTDIR/iqtree/panaroo_core_snps" "MFP+ASC" \
    "$OUTDIR/logs/04_iqtree_panaroo_snps.stdout.log" \
    "$OUTDIR/logs/04_iqtree_panaroo_snps.stderr.log"
fi

if [[ "$MODE" == "panaroo_roary" ]]; then
  if command -v roary >/dev/null 2>&1; then
    mkdir -p "$OUTDIR/roary"
    echo "Running Roary comparator with BLASTP identity cutoff 95..."
    roary \
      -e \
      --mafft \
      -i 95 \
      -p "$THREADS" \
      -f "$OUTDIR/roary" \
      "${GFF_FILES[@]}" \
      > "$OUTDIR/logs/05_roary.stdout.log" \
      2> "$OUTDIR/logs/05_roary.stderr.log"
  else
    echo "Roary requested but not found; skipping Roary comparator. See envs/pangenome_phylogeny.yml." | tee "$OUTDIR/logs/05_roary.stderr.log"
  fi
fi

if [[ "$SKIP_FIGURES" -ne 1 ]]; then
  FIG_ARGS=(
    --outdir "$OUTDIR/figures"
    --panaroo-gpa "$OUTDIR/panaroo/gene_presence_absence.csv"
    --core-tree "$OUTDIR/iqtree/panaroo_core.treefile"
  )
  if [[ -s "$OUTDIR/iqtree/panaroo_core_snps.treefile" ]]; then
    FIG_ARGS+=(--snp-tree "$OUTDIR/iqtree/panaroo_core_snps.treefile")
  fi
  if [[ -s "$OUTDIR/roary/gene_presence_absence.csv" ]]; then
    FIG_ARGS+=(--roary-gpa "$OUTDIR/roary/gene_presence_absence.csv")
  fi
  if [[ -n "$METADATA" ]]; then
    FIG_ARGS+=(--metadata "$METADATA")
  fi
  echo "Generating pangenome and phylogeny figures..."
  python "$WORKFLOW_DIR/scripts/generate_pangenome_phylogeny_figures.py" "${FIG_ARGS[@]}" \
    > "$OUTDIR/logs/06_generate_figures.stdout.log" \
    2> "$OUTDIR/logs/06_generate_figures.stderr.log"
fi

{
  echo "finished=$(date -Is)"
  echo
  echo "Primary outputs:"
  find "$OUTDIR" -maxdepth 3 -type f \
    \( -name '*.treefile' -o -name '*.iqtree' -o -name 'gene_presence_absence.csv' -o -name '*.tiff' -o -name '*.pdf' -o -name '*.txt' -o -name '*.tsv' \) \
    | sort
} | tee "$OUTDIR/run_manifest/run_summary.txt"

echo "Done: $OUTDIR"

#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  bash 06_runs/_validation/commands/52_crispr_minced_validation.sh [--force] [--dry-run]

Runs bounded direct MinCED validation for CRISPR array and spacer extraction.
This uses a tiny synthetic positive control and the existing Bactopia test
assembly as a real technical fixture. No database is downloaded or required.

Outputs:
  07_results/_validation/accessory_crispr_minced/
  08_reports/workspace_readiness/accessory_crispr_minced_validation.json
  08_reports/workspace_readiness/accessory_crispr_minced_validation.md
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

MINCED_BIN="${MINCED_BIN:-/home/ai-pc/miniconda3/envs/prokka_new/bin/minced}"
SOURCE_ASSEMBLY="$ROOT/07_results/_validation/bactopia_test/SRR2838702/main/assembler/SRR2838702.fna.gz"
VALIDATION_DIR="$ROOT/07_results/_validation/accessory_crispr_minced"
INPUT_DIR="$VALIDATION_DIR/input"
RESULTS_DIR="$VALIDATION_DIR/results"
LOG_DIR="$ROOT/10_logs"
REPORT_DIR="$ROOT/08_reports/workspace_readiness"
LOG="$LOG_DIR/accessory_crispr_minced_$(date -u +%Y%m%d_%H%M%S).log"

if [ ! -x "$MINCED_BIN" ]; then
  echo "ERROR: MinCED executable is missing or not executable: $MINCED_BIN" >&2
  exit 1
fi
if [ ! -s "$SOURCE_ASSEMBLY" ]; then
  echo "ERROR: source assembly is missing: $SOURCE_ASSEMBLY" >&2
  exit 1
fi
if [ "$DRY_RUN" != "yes" ] && [ "$FORCE" != "yes" ] && [ -d "$RESULTS_DIR" ] && find "$RESULTS_DIR" -mindepth 1 -print -quit | grep -q .; then
  echo "ERROR: output directory is not empty: $RESULTS_DIR" >&2
  echo "Use --force to overwrite generated validation outputs." >&2
  exit 2
fi

printf 'MINCED_BIN=%q bash %q --force\n' "$MINCED_BIN" "$ROOT/06_runs/_validation/commands/52_crispr_minced_validation.sh"
printf 'INPUT_REAL_FIXTURE\t%s\n' "$SOURCE_ASSEMBLY"
printf 'OUTPUT_DIR\t%s\n' "$VALIDATION_DIR"
if [ "$DRY_RUN" = "yes" ]; then
  exit 0
fi

mkdir -p "$INPUT_DIR" "$RESULTS_DIR" "$LOG_DIR" "$REPORT_DIR"
exec > >(tee "$LOG") 2>&1

cat > "$INPUT_DIR/synthetic_crispr_positive.fna.tmp" <<'EOF'
>synthetic_crispr_positive
AAAAAAGTTCACTGCCGTACAGGCAGCTTAGGACCTGATCGTACCGATCGTACGATCGTACGTTCACTGCCGTACAGGCAGCTTAGCGTACGATCGATGCTAGCTAGCTAGCTAGTGTTCACTGCCGTACAGGCAGCTTAGGCTAGCTAGCATCGATCGTACGATCGATCGTTCACTGCCGTACAGGCAGCTTAAAAAA
EOF
mv "$INPUT_DIR/synthetic_crispr_positive.fna.tmp" "$INPUT_DIR/synthetic_crispr_positive.fna"
gzip -cd "$SOURCE_ASSEMBLY" > "$INPUT_DIR/SRR2838702_bactopia.fna"
sha256sum "$SOURCE_ASSEMBLY" "$INPUT_DIR/synthetic_crispr_positive.fna" "$INPUT_DIR/SRR2838702_bactopia.fna" > "$INPUT_DIR/checksums.sha256"

MINCED_VERSION="$("$MINCED_BIN" --version 2>&1 | tr -d '\r' | head -n 1)"
{
  printf 'field\tvalue\n'
  printf 'validation_question\t%s\n' 'technical MinCED CRISPR array and spacer extraction route validation'
  printf 'tool_path\t%s\n' "$MINCED_BIN"
  printf 'tool_version\t%s\n' "$MINCED_VERSION"
  printf 'synthetic_positive_control\t%s\n' "$INPUT_DIR/synthetic_crispr_positive.fna"
  printf 'source_bactopia_assembly\t%s\n' "$SOURCE_ASSEMBLY"
  printf 'database_required\t%s\n' 'none'
  printf 'expected_positive_control\t%s\n' 'at least one CRISPR repeat_region and at least three spacers'
  printf 'limitations\t%s\n' 'Technical route validation only; MinCED array/spacer detection does not assign spacer targets, CRISPR-Cas functionality, immunity, or biological phenotype.'
} > "$INPUT_DIR/provenance.tsv"

run_minced() {
  local sample="$1"
  local source="$2"
  local sample_dir="$RESULTS_DIR/$sample"
  mkdir -p "$sample_dir"
  rm -f \
    "$sample_dir/$sample.fna" \
    "$sample_dir/$sample.crisprs.txt" \
    "$sample_dir/$sample.crisprs.gff" \
    "$sample_dir/$sample.crisprs_spacers.fa" \
    "$sample_dir/${sample}_spacers.fa"
  cp "$source" "$sample_dir/$sample.fna"
  (
    cd "$sample_dir"
    "$MINCED_BIN" -spacers "$sample.fna" "$sample.crisprs.txt" "$sample.crisprs.gff"
    [ -e "${sample}.crisprs_spacers.fa" ] || : > "${sample}.crisprs_spacers.fa"
  )
}

run_minced "synthetic_crispr_positive" "$INPUT_DIR/synthetic_crispr_positive.fna"
run_minced "SRR2838702_bactopia" "$INPUT_DIR/SRR2838702_bactopia.fna"

python3 - "$ROOT" "$VALIDATION_DIR" "$REPORT_DIR" "$LOG" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

root = Path(sys.argv[1])
validation_dir = Path(sys.argv[2])
report_dir = Path(sys.argv[3])
log = Path(sys.argv[4])
input_dir = validation_dir / "input"
results_dir = validation_dir / "results"
samples = ["synthetic_crispr_positive", "SRR2838702_bactopia"]


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def count_repeat_regions(path: Path) -> int:
    if not path.is_file():
        return 0
    count = 0
    with path.open() as handle:
        for line in handle:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) >= 3 and fields[2] == "repeat_region":
                count += 1
    return count


def count_fasta_records(path: Path) -> int:
    if not path.is_file():
        return 0
    with path.open() as handle:
        return sum(1 for line in handle if line.startswith(">"))


sample_summaries = {}
checks = [
    {"name": "provenance", "pass": (input_dir / "provenance.tsv").is_file(), "detail": rel(input_dir / "provenance.tsv")},
    {"name": "checksums", "pass": (input_dir / "checksums.sha256").is_file(), "detail": rel(input_dir / "checksums.sha256")},
]
for sample in samples:
    sample_dir = results_dir / sample
    txt = sample_dir / f"{sample}.crisprs.txt"
    gff = sample_dir / f"{sample}.crisprs.gff"
    spacers = sample_dir / f"{sample}.crisprs_spacers.fa"
    repeat_regions = count_repeat_regions(gff)
    spacer_records = count_fasta_records(spacers)
    sample_summaries[sample] = {
        "txt": rel(txt),
        "gff": rel(gff),
        "spacers": rel(spacers),
        "repeat_regions": repeat_regions,
        "spacer_records": spacer_records,
        "txt_size_bytes": txt.stat().st_size if txt.is_file() else 0,
    }
    checks.extend(
        [
            {"name": f"{sample}_txt_exists", "pass": txt.is_file(), "detail": rel(txt)},
            {"name": f"{sample}_gff_exists", "pass": gff.is_file() and gff.stat().st_size > 0, "detail": rel(gff)},
            {"name": f"{sample}_spacers_exists", "pass": spacers.is_file(), "detail": rel(spacers)},
        ]
    )

positive = sample_summaries["synthetic_crispr_positive"]
checks.extend(
    [
        {"name": "positive_control_repeat_region_count", "pass": positive["repeat_regions"] >= 1, "detail": positive["repeat_regions"]},
        {"name": "positive_control_spacer_count", "pass": positive["spacer_records"] >= 3, "detail": positive["spacer_records"]},
    ]
)

status = "TECHNICAL_PASS_WITH_LIMITATIONS" if all(check["pass"] for check in checks) else "FAIL"
summary = {
    "status": status,
    "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "route": "direct_minced_crispr_arrays_spacers",
    "validation_dir": rel(validation_dir),
    "log": rel(log),
    "report_md": "08_reports/workspace_readiness/accessory_crispr_minced_validation.md",
    "checks": checks,
    "samples": sample_summaries,
    "limitation": "Technical route validation only; MinCED array/spacer detection does not assign spacer targets, CRISPR-Cas functionality, immunity, or biological phenotype.",
}
json_path = report_dir / "accessory_crispr_minced_validation.json"
json_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

md_lines = [
    "# Accessory CRISPR MinCED Validation",
    "",
    f"Status: `{status}`",
    f"Checked UTC: `{summary['checked_utc']}`",
    "",
    "## Sample Counts",
    "",
    "| Sample | Repeat regions | Spacer records |",
    "| --- | ---: | ---: |",
]
for sample, values in sample_summaries.items():
    md_lines.append(f"| `{sample}` | `{values['repeat_regions']}` | `{values['spacer_records']}` |")
md_lines.extend(["", "## Checks", ""])
for check in checks:
    md_lines.append(f"- `{check['name']}`: `{check['pass']}`")
md_lines.extend(["", "## Limitations", "", f"- {summary['limitation']}"])
(report_dir / "accessory_crispr_minced_validation.md").write_text("\n".join(md_lines) + "\n")
print(f"STATUS\t{status}")
raise SystemExit(0 if status == "TECHNICAL_PASS_WITH_LIMITATIONS" else 1)
PY

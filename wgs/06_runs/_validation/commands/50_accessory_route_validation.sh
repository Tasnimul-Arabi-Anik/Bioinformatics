#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  bash 06_runs/_validation/commands/50_accessory_route_validation.sh [--force] [--dry-run]

Runs a bounded direct ABRicate validation on an existing Bactopia test assembly
against existing ABRicate databases. This does not download data or databases.

Outputs:
  07_results/_validation/accessory_abricate_legacy/
  08_reports/workspace_readiness/accessory_abricate_legacy_validation.json
  08_reports/workspace_readiness/accessory_abricate_legacy_validation.md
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

SOURCE_ASSEMBLY="$ROOT/07_results/_validation/bactopia_test/SRR2838702/main/assembler/SRR2838702.fna.gz"
DB_ROOT="${ABRICATE_DATADIR:-/mnt/storage/db/abricate/legacy_abricate_env/current}"
VALIDATION_DIR="$ROOT/07_results/_validation/accessory_abricate_legacy"
INPUT_DIR="$VALIDATION_DIR/input"
RESULTS_DIR="$VALIDATION_DIR/results"
LOG_DIR="$ROOT/10_logs"
REPORT_DIR="$ROOT/08_reports/workspace_readiness"
LOG="$LOG_DIR/accessory_abricate_legacy_$(date -u +%Y%m%d_%H%M%S).log"
DATABASES=(resfinder vfdb plasmidfinder)

if [ ! -s "$SOURCE_ASSEMBLY" ]; then
  echo "ERROR: source assembly is missing: $SOURCE_ASSEMBLY" >&2
  exit 1
fi
if [ ! -e "$DB_ROOT" ]; then
  echo "ERROR: ABRicate database root is missing: $DB_ROOT" >&2
  exit 1
fi
if ! command -v conda >/dev/null 2>&1; then
  echo "ERROR: conda is required to run the existing abricate_env" >&2
  exit 1
fi
if [ "$DRY_RUN" != "yes" ] && [ "$FORCE" != "yes" ] && [ -d "$RESULTS_DIR" ] && find "$RESULTS_DIR" -mindepth 1 -print -quit | grep -q .; then
  echo "ERROR: output directory is not empty: $RESULTS_DIR" >&2
  echo "Use --force to overwrite generated validation outputs." >&2
  exit 2
fi

mkdir -p "$INPUT_DIR" "$RESULTS_DIR" "$LOG_DIR" "$REPORT_DIR"

CMD_TEXT="ABRICATE_DATADIR=$DB_ROOT conda run -n abricate_env abricate --db <resfinder|vfdb|plasmidfinder> input/SRR2838702.fna"
printf '%s\n' "$CMD_TEXT"
if [ "$DRY_RUN" = "yes" ]; then
  exit 0
fi

exec > >(tee "$LOG") 2>&1

gzip -cd "$SOURCE_ASSEMBLY" > "$INPUT_DIR/SRR2838702.fna"
sha256sum "$SOURCE_ASSEMBLY" "$INPUT_DIR/SRR2838702.fna" > "$INPUT_DIR/checksums.sha256"

ABRICATE_VERSION="$(conda run -n abricate_env abricate --version | tr -d '\r')"
{
  printf 'field\tvalue\n'
  printf 'validation_question\t%s\n' 'technical ABRicate AMR/virulence/plasmid BLAST-screen route validation'
  printf 'source_assembly\t%s\n' "$SOURCE_ASSEMBLY"
  printf 'database_root\t%s\n' "$DB_ROOT"
  printf 'tool_version\t%s\n' "$ABRICATE_VERSION"
  printf 'databases\t%s\n' "$(IFS=,; echo "${DATABASES[*]}")"
  printf 'limitation\t%s\n' 'Direct technical validation only; database age, thresholds, and biological interpretation remain project-specific.'
} > "$INPUT_DIR/provenance.tsv"

ABRICATE_DATADIR="$DB_ROOT" conda run -n abricate_env abricate --list > "$RESULTS_DIR/abricate_database_list.tsv"

for db in "${DATABASES[@]}"; do
  ABRICATE_DATADIR="$DB_ROOT" conda run -n abricate_env abricate \
    --db "$db" \
    "$INPUT_DIR/SRR2838702.fna" \
    > "$RESULTS_DIR/SRR2838702.${db}.tsv"
done

ABRICATE_DATADIR="$DB_ROOT" conda run -n abricate_env abricate --summary \
  "$RESULTS_DIR"/SRR2838702.*.tsv \
  > "$RESULTS_DIR/abricate.summary.tsv"

python3 - "$ROOT" "$VALIDATION_DIR" "$REPORT_DIR" "$LOG" <<'PY'
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

root = Path(sys.argv[1])
validation_dir = Path(sys.argv[2])
report_dir = Path(sys.argv[3])
log = Path(sys.argv[4])
results = validation_dir / "results"
input_dir = validation_dir / "input"
required = [
    results / "abricate_database_list.tsv",
    results / "SRR2838702.resfinder.tsv",
    results / "SRR2838702.vfdb.tsv",
    results / "SRR2838702.plasmidfinder.tsv",
    results / "abricate.summary.tsv",
    input_dir / "provenance.tsv",
]
checks = []
for path in required:
    checks.append({"name": path.name, "path": str(path.relative_to(root)), "pass": path.is_file() and path.stat().st_size > 0})

hit_counts = {}
for path in results.glob("SRR2838702.*.tsv"):
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        hit_counts[path.stem.replace("SRR2838702.", "")] = sum(1 for _ in reader)

status = "TECHNICAL_PASS_WITH_LIMITATIONS" if all(check["pass"] for check in checks) else "FAIL"
summary = {
    "status": status,
    "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "route": "direct_abricate_legacy",
    "validation_dir": str(validation_dir.relative_to(root)),
    "log": str(log.relative_to(root)),
    "report_md": "08_reports/workspace_readiness/accessory_abricate_legacy_validation.md",
    "checks": checks,
    "hit_counts": hit_counts,
    "limitation": "Direct technical validation only; database age, thresholds, and biological interpretation remain project-specific.",
}
json_path = report_dir / "accessory_abricate_legacy_validation.json"
json_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
md_lines = [
    "# Accessory ABRicate Legacy Validation",
    "",
    f"Status: `{status}`",
    f"Checked UTC: `{summary['checked_utc']}`",
    "",
    "## Hit Counts",
    "",
]
for db, count in sorted(hit_counts.items()):
    md_lines.append(f"- `{db}`: `{count}` rows")
md_lines.extend(["", "## Limitations", "", f"- {summary['limitation']}"])
(report_dir / "accessory_abricate_legacy_validation.md").write_text("\n".join(md_lines) + "\n")
print(f"STATUS\t{status}")
PY

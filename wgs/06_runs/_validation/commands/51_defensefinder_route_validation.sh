#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  bash 06_runs/_validation/commands/51_defensefinder_route_validation.sh [--force] [--dry-run]

Runs Bactopia v4.0.0 DefenseFinder on the existing Bactopia test output.
The DefenseFinder/CasFinder model tarball is cached under /mnt/storage/db.

Outputs:
  /mnt/storage/db/defensefinder/bactopia_v4.0.0_models/
  07_results/_validation/accessory_defensefinder/
  08_reports/workspace_readiness/accessory_defensefinder_validation.json
  08_reports/workspace_readiness/accessory_defensefinder_validation.md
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
export NXF_OFFLINE="${NXF_OFFLINE:-true}"
export BACTOPIA_CACHEDIR="${BACTOPIA_CACHEDIR:-$ROOT/04_workflows/bactopia_cache}"

BACTOPIA_RESULTS="$ROOT/07_results/_validation/bactopia_test"
VALIDATION_DIR="$ROOT/07_results/_validation/accessory_defensefinder"
INPUT_DIR="$VALIDATION_DIR/input"
OUTDIR="$VALIDATION_DIR/results"
WORKDIR="$ROOT/04_workflows/work/accessory_defensefinder"
MODEL_CACHE="${DEFENSEFINDER_DATASETS_CACHE:-/mnt/storage/db/defensefinder/bactopia_v4.0.0_models}"
LOG_DIR="$ROOT/10_logs"
REPORT_DIR="$ROOT/08_reports/workspace_readiness"
WORKFLOW_PATH="$ROOT/04_workflows/nextflow_home/assets/bactopia/bactopia/workflows/bactopia-tools/defensefinder"
LOG="$LOG_DIR/accessory_defensefinder_$(date -u +%Y%m%d_%H%M%S).log"

if [ ! -d "$BACTOPIA_RESULTS" ]; then
  echo "ERROR: Bactopia validation results are missing: $BACTOPIA_RESULTS" >&2
  exit 1
fi
if [ ! -s "$BACTOPIA_RESULTS/SRR2838702/main/annotator/prokka/SRR2838702.faa.gz" ]; then
  echo "ERROR: expected Bactopia protein FASTA is missing under: $BACTOPIA_RESULTS" >&2
  exit 1
fi
if [ ! -s "$WORKFLOW_PATH/main.nf" ]; then
  echo "ERROR: cached Bactopia DefenseFinder workflow is missing: $WORKFLOW_PATH" >&2
  exit 1
fi
if [ "$DRY_RUN" != "yes" ] && [ "$FORCE" != "yes" ] && [ -d "$OUTDIR" ] && find "$OUTDIR" -mindepth 1 -print -quit | grep -q .; then
  echo "ERROR: output directory is not empty: $OUTDIR" >&2
  echo "Use --force to overwrite generated validation outputs." >&2
  exit 2
fi

mkdir -p "$INPUT_DIR" "$OUTDIR" "$WORKDIR" "$MODEL_CACHE" "$LOG_DIR" "$REPORT_DIR" "$BACTOPIA_CACHEDIR"

cat > "$INPUT_DIR/provenance.tsv.tmp" <<EOF
field	value
validation_question	technical Bactopia DefenseFinder accessory route validation
source_bactopia_results	$BACTOPIA_RESULTS
workflow	bactopia/bactopia
workflow_version	v4.0.0
workflow_tool	defensefinder
workflow_path	$WORKFLOW_PATH
container	biocontainers/defense-finder:2.0.1--pyhdfd78af_0
defense_finder_version_recorded_by_bactopia	2.0.0
defense_finder_container_version	2.0.1
defense_finder_models_version	2.0.2
casfinder_models_version	3.1.0
model_cache	$MODEL_CACHE
defense_finder_models_url	https://github.com/mdmparis/defense-finder-models/archive/refs/tags/2.0.2.tar.gz
casfinder_models_url	https://github.com/macsy-models/CasFinder/archive/refs/tags/3.1.0.tar.gz
limitations	Technical route validation only; defense-system biological interpretation depends on model versions, gene context, assembly quality, and project question.
EOF
mv "$INPUT_DIR/provenance.tsv.tmp" "$INPUT_DIR/provenance.tsv"

CMD=(
  nextflow run "$WORKFLOW_PATH"
  -profile docker
  -c "$ROOT/05_configs/nextflow_wgs_local.config"
  -work-dir "$WORKDIR"
  -resume
  --bactopia "$BACTOPIA_RESULTS"
  --outdir "$OUTDIR"
  --datasets_cache "$MODEL_CACHE"
  --max_cpus 8
  --max_memory 32.GB
)
if [ "$FORCE" = "yes" ]; then
  CMD+=(--force)
fi

printf '%q ' "${CMD[@]}"
printf '\n'
if [ "$DRY_RUN" = "yes" ]; then
  exit 0
fi

"${CMD[@]}" 2>&1 | tee "$LOG"

python3 - "$ROOT" "$VALIDATION_DIR" "$MODEL_CACHE" "$REPORT_DIR" "$LOG" <<'PY'
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

root = Path(sys.argv[1])
validation_dir = Path(sys.argv[2])
model_cache = Path(sys.argv[3])
report_dir = Path(sys.argv[4])
log = Path(sys.argv[5])
results = validation_dir / "results"
input_dir = validation_dir / "input"


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


genes = sorted(results.glob("*/tools/defensefinder/*_defense_finder_genes.tsv"))
systems = sorted(results.glob("*/tools/defensefinder/*_defense_finder_systems.tsv"))
hmmer = sorted(results.glob("*/tools/defensefinder/*_defense_finder_hmmer.tsv"))
versions = sorted(results.glob("*/tools/defensefinder/logs/**/versions.yml")) + sorted(results.glob("bactopia-runs/**/versions.yml"))
model_tars = sorted(model_cache.glob("**/defense-finder-models-2.0.2.tar"))
nf_reports = sorted(results.glob("bactopia-runs/**/nf-reports/defensefinder-report.html"))

checks = [
    {"name": "result_dir_exists", "pass": results.is_dir(), "detail": rel(results)},
    {"name": "genes_tsv", "pass": any(path.is_file() and path.stat().st_size > 0 for path in genes), "detail": [rel(path) for path in genes]},
    {"name": "systems_tsv", "pass": any(path.is_file() and path.stat().st_size > 0 for path in systems), "detail": [rel(path) for path in systems]},
    {"name": "hmmer_tsv", "pass": any(path.is_file() and path.stat().st_size > 0 for path in hmmer), "detail": [rel(path) for path in hmmer]},
    {"name": "versions", "pass": any(path.is_file() and path.stat().st_size > 0 for path in versions), "detail": [rel(path) for path in versions[:5]]},
    {"name": "model_cache_tar", "pass": any(path.is_file() and path.stat().st_size > 0 for path in model_tars), "detail": [rel(path) for path in model_tars]},
    {"name": "provenance", "pass": (input_dir / "provenance.tsv").is_file(), "detail": rel(input_dir / "provenance.tsv")},
    {"name": "nextflow_report", "pass": any(path.is_file() and path.stat().st_size > 0 for path in nf_reports), "detail": [rel(path) for path in nf_reports]},
]


def count_rows(path: Path) -> int:
    if not path.is_file() or path.stat().st_size == 0:
        return 0
    with path.open(newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        next(reader, None)
        return sum(1 for row in reader if row)


hit_counts = {
    "genes": sum(count_rows(path) for path in genes),
    "systems": sum(count_rows(path) for path in systems),
    "hmmer": sum(count_rows(path) for path in hmmer),
}
status = "TECHNICAL_PASS_WITH_LIMITATIONS" if all(check["pass"] for check in checks) else "FAIL"
summary = {
    "status": status,
    "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "route": "bactopia_defensefinder",
    "validation_dir": rel(validation_dir),
    "model_cache": str(model_cache),
    "model_tar": rel(model_tars[0]) if model_tars else "",
    "log": rel(log),
    "report_md": "08_reports/workspace_readiness/accessory_defensefinder_validation.md",
    "checks": checks,
    "hit_counts": hit_counts,
    "limitation": "Technical route validation only; defense-system biological interpretation depends on model versions, gene context, assembly quality, and project question.",
}
json_path = report_dir / "accessory_defensefinder_validation.json"
json_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

md_lines = [
    "# Accessory DefenseFinder Validation",
    "",
    f"Status: `{status}`",
    f"Checked UTC: `{summary['checked_utc']}`",
    f"Model cache: `{model_cache}`",
    f"Model tar: `{summary['model_tar']}`",
    "",
    "## Hit Counts",
    "",
]
for key, value in hit_counts.items():
    md_lines.append(f"- `{key}`: `{value}` rows")
md_lines.extend(["", "## Checks", ""])
for check in checks:
    md_lines.append(f"- `{check['name']}`: `{check['pass']}`")
md_lines.extend(["", "## Limitations", "", f"- {summary['limitation']}"])
(report_dir / "accessory_defensefinder_validation.md").write_text("\n".join(md_lines) + "\n")
print(f"STATUS\t{status}")
PY

#!/usr/bin/env python3
"""Create reusable project blueprint files for a metagenomics project."""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import stat
from datetime import datetime, timezone
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
PROJECT_RE = re.compile(r"[A-Za-z0-9._-]+")
MASTER_COLUMNS = [
    "sample",
    "project",
    "input_type",
    "platform",
    "read1",
    "read2",
    "long_reads",
    "assembly",
    "bins",
    "host",
    "group",
    "source",
    "collection_date",
    "notes",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create project-level metadata, route-decision, database-decision, "
            "run-manifest, and command-stub files without touching raw data."
        )
    )
    parser.add_argument("--project", required=True, help="Project name, e.g. gut_study_001.")
    parser.add_argument("--title", help="Human-readable project title. Defaults to the project name.")
    parser.add_argument(
        "--metadata",
        help="Optional existing master metadata CSV to copy into 01_metadata/<project>/master_metadata.csv.",
    )
    parser.add_argument("--force", action="store_true", help="Overwrite existing blueprint files.")
    parser.add_argument("--json", action="store_true", help="Print a JSON summary.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def valid_project_name(value: str) -> bool:
    return bool(PROJECT_RE.fullmatch(value)) and value not in {".", ".."}


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT_DIR))
    except ValueError:
        return str(path)


def write_text(path: Path, content: str, *, force: bool, executable: bool = False) -> str:
    if path.exists() and not force:
        return "exists"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if executable:
        mode = path.stat().st_mode
        path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return "written" if not path.exists() else "written"


def copy_template(src: Path, dest: Path, *, project: str, force: bool) -> str:
    if dest.exists() and not force:
        return "exists"
    text = src.read_text(encoding="utf-8").replace("<project>", project)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    return "written"


def write_master_metadata(dest: Path, *, source: Path | None, project: str, force: bool) -> str:
    if dest.exists() and not force:
        return "exists"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if source:
        if not source.exists():
            raise FileNotFoundError(f"Metadata source does not exist: {source}")
        shutil.copyfile(source, dest)
        return "copied"
    with dest.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(MASTER_COLUMNS)
    return "written"


def command_header(project: str) -> str:
    return f"""#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${{BASH_SOURCE[0]}}")/../../.." && pwd)"
PROJECT="{project}"
cd "$ROOT"

"""


def command_files(project: str) -> dict[str, str]:
    header = command_header(project)
    return {
        "00_blueprint_audit.sh": header
        + """python3 09_scripts/24_audit_project_blueprint.py --project "$PROJECT"
""",
        "01_readiness_audit.sh": header
        + """python3 09_scripts/05_project_readiness_audit.py --project "$PROJECT"
""",
        "02_write_samplesheets.sh": header
        + """python3 09_scripts/05_project_readiness_audit.py --project "$PROJECT" --write-samplesheets
""",
        "10_taxprofiler_pilot.sh": header
        + """python3 09_scripts/05_project_readiness_audit.py --project "$PROJECT" --assert-route taxprofiler

: "${TAXPROFILER_DB_SHEET:?Set TAXPROFILER_DB_SHEET to a validated database sheet.}"
TAXPROFILER_EXTRA_ARGS="${TAXPROFILER_EXTRA_ARGS:---run_kraken2 --run_bracken}"
read -r -a TAXPROFILER_ARGS <<< "$TAXPROFILER_EXTRA_ARGS"

bash 09_scripts/run_taxprofiler.sh \\
  --samplesheet "02_samplesheets/$PROJECT/taxprofiler_samplesheet.csv" \\
  --databases "$TAXPROFILER_DB_SHEET" \\
  --outdir "07_results/$PROJECT/taxprofiler/pilot_001" \\
  --pipeline-version 2.0.0 \\
  -- "${TAXPROFILER_ARGS[@]}"
""",
        "11_taxprofiler_assert.sh": header
        + """RESULT_DIR="${TAXPROFILER_RESULT_DIR:-07_results/$PROJECT/taxprofiler/pilot_001}"
REPORT_DIR="08_reports/project_readiness/$PROJECT"
mkdir -p "$REPORT_DIR"

python3 09_scripts/check_validation_outputs.py \\
  --pipeline taxprofiler \\
  --version 2.0.0 \\
  --result-dir "$RESULT_DIR" \\
  --json-output "$REPORT_DIR/taxprofiler_pilot_001_output_assertion.json"
""",
        "20_mag_run.sh": header
        + """python3 09_scripts/05_project_readiness_audit.py --project "$PROJECT" --assert-route mag

bash 09_scripts/run_mag.sh \\
  --samplesheet "02_samplesheets/$PROJECT/mag_samplesheet.csv" \\
  --outdir "07_results/$PROJECT/mag/run_001" \\
  --pipeline-version 5.4.2
""",
        "21_mag_assert.sh": header
        + """RESULT_DIR="${MAG_RESULT_DIR:-07_results/$PROJECT/mag/run_001}"
REPORT_DIR="${MAG_ASSERTION_OUTDIR:-08_reports/project_readiness/$PROJECT}"
ASSERTION_ID="${MAG_ASSERTION_ID:-${PROJECT}_mag_run_001}"
mkdir -p "$REPORT_DIR"

python3 09_scripts/17_assert_mag_reproduction.py \\
  --id "$ASSERTION_ID" \\
  --result-dir "$RESULT_DIR" \\
  --outdir "$REPORT_DIR" \\
  --claim-mode "${MAG_CLAIM_MODE:-technical}" \\
  --expected-assembly-min-bp "${MAG_EXPECTED_ASSEMBLY_MIN_BP:-1}" \\
  --expected-bin-min "${MAG_EXPECTED_BIN_MIN:-0}" \\
  --json
""",
        "30_ampliseq_run.sh": header
        + """python3 09_scripts/05_project_readiness_audit.py --project "$PROJECT" --assert-route ampliseq

: "${AMPLISEQ_METADATA:?Set AMPLISEQ_METADATA to the project ampliseq metadata TSV.}"
: "${AMPLISEQ_FW_PRIMER:?Set AMPLISEQ_FW_PRIMER to the forward primer.}"
: "${AMPLISEQ_RV_PRIMER:?Set AMPLISEQ_RV_PRIMER to the reverse primer.}"

bash 09_scripts/run_ampliseq.sh \\
  --samplesheet "02_samplesheets/$PROJECT/ampliseq_samplesheet.tsv" \\
  --metadata "$AMPLISEQ_METADATA" \\
  --fw-primer "$AMPLISEQ_FW_PRIMER" \\
  --rv-primer "$AMPLISEQ_RV_PRIMER" \\
  --outdir "07_results/$PROJECT/ampliseq/run_001" \\
  --pipeline-version 2.17.0
""",
        "31_ampliseq_assert.sh": header
        + """RESULT_DIR="${AMPLISEQ_RESULT_DIR:-07_results/$PROJECT/ampliseq/run_001}"
REPORT_DIR="08_reports/project_readiness/$PROJECT"
mkdir -p "$REPORT_DIR"

python3 09_scripts/check_validation_outputs.py \\
  --pipeline ampliseq \\
  --version 2.17.0 \\
  --result-dir "$RESULT_DIR" \\
  --json-output "$REPORT_DIR/ampliseq_run_001_output_assertion.json"
""",
        "40_funcscan_run.sh": header
        + """python3 09_scripts/05_project_readiness_audit.py --project "$PROJECT" --assert-route funcscan

bash 09_scripts/run_funcscan.sh \\
  --input "02_samplesheets/$PROJECT/funcscan_samplesheet.csv" \\
  --outdir "07_results/$PROJECT/funcscan/run_001" \\
  --pipeline-version 3.0.0
""",
        "41_funcscan_assert.sh": header
        + """RESULT_DIR="${FUNCSCAN_RESULT_DIR:-07_results/$PROJECT/funcscan/run_001}"
REPORT_DIR="08_reports/project_readiness/$PROJECT"
mkdir -p "$REPORT_DIR"

python3 09_scripts/check_validation_outputs.py \\
  --pipeline funcscan \\
  --version 3.0.0 \\
  --result-dir "$RESULT_DIR" \\
  --json-output "$REPORT_DIR/funcscan_run_001_output_assertion.json"
""",
    }


def project_readme(project: str, title: str) -> str:
    return f"""# {title}

Project blueprint for `{project}`.

## Start Here

1. Fill `master_metadata.csv` with real sample paths.
2. Review `project_route_decisions.tsv` and enable only biologically justified routes.
3. Review `database_decision_manifest.tsv` and select databases only after version/build, path or URL, source URL, expected size, required input, interpreted output, license/reuse, biological reason, and limitation are documented.
4. Run:

```bash
python3 09_scripts/24_audit_project_blueprint.py --project {project}
python3 09_scripts/05_project_readiness_audit.py --project {project}
```

5. Generate samplesheets only after blocking issues are fixed:

```bash
python3 09_scripts/05_project_readiness_audit.py --project {project} --write-samplesheets
```

Command stubs are in `06_runs/{project}/commands/`, including post-run output assertion stubs. Passing a technical output assertion is required before biological interpretation, but it is not biological validation by itself.
"""


def main() -> int:
    args = parse_args()
    project = args.project.strip()
    if not valid_project_name(project):
        raise SystemExit(f"Invalid project name: {project!r}. Use letters, numbers, dots, underscores, or hyphens.")

    title = args.title or project
    metadata_source = Path(args.metadata).expanduser().resolve() if args.metadata else None

    folders = [
        ROOT_DIR / "00_raw" / project,
        ROOT_DIR / "01_metadata" / project,
        ROOT_DIR / "02_samplesheets" / project,
        ROOT_DIR / "06_runs" / project / "commands",
        ROOT_DIR / "07_results" / project,
        ROOT_DIR / "08_reports" / "project_readiness" / project,
        ROOT_DIR / "08_reports" / "project_blueprints" / project,
    ]
    for folder in folders:
        folder.mkdir(parents=True, exist_ok=True)

    written: list[dict[str, str]] = []
    metadata_dir = ROOT_DIR / "01_metadata" / project
    run_dir = ROOT_DIR / "06_runs" / project

    status = write_master_metadata(
        metadata_dir / "master_metadata.csv",
        source=metadata_source,
        project=project,
        force=args.force,
    )
    written.append({"path": rel(metadata_dir / "master_metadata.csv"), "status": status})

    template_map = {
        ROOT_DIR / "templates" / "project_route_decisions.tsv": metadata_dir / "project_route_decisions.tsv",
        ROOT_DIR / "templates" / "database_decision_manifest.tsv": metadata_dir / "database_decision_manifest.tsv",
        ROOT_DIR / "templates" / "project_methods_checklist.tsv": metadata_dir / "project_methods_checklist.tsv",
        ROOT_DIR / "templates" / "project_run_manifest.tsv": run_dir / "project_run_manifest.tsv",
    }
    for src, dest in template_map.items():
        status = copy_template(src, dest, project=project, force=args.force)
        written.append({"path": rel(dest), "status": status})

    readme_path = metadata_dir / "README.md"
    status = write_text(readme_path, project_readme(project, title), force=args.force)
    written.append({"path": rel(readme_path), "status": status})

    for name, content in command_files(project).items():
        path = run_dir / "commands" / name
        status = write_text(path, content, force=args.force, executable=True)
        written.append({"path": rel(path), "status": status})

    summary = {
        "project": project,
        "title": title,
        "created_utc": now_utc(),
        "workspace": str(ROOT_DIR),
        "files": written,
        "next_commands": [
            f"python3 09_scripts/24_audit_project_blueprint.py --project {project}",
            f"python3 09_scripts/05_project_readiness_audit.py --project {project}",
        ],
    }
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"Project blueprint ready for {project}")
        for item in written:
            print(f"{item['status']}\t{item['path']}")
        print("Next:")
        for command in summary["next_commands"]:
            print(command)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

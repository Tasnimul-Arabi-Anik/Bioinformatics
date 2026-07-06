#!/usr/bin/env python3
"""Audit WGS workspace bootstrap readiness without launching analyses."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_readiness"
REQUIRED_FILES = [
    "AGENTS.md",
    "README.md",
    "docs/future_agent_quickstart.md",
    "docs/future_agent_runbook.md",
    "docs/command_index.md",
    "docs/analysis_routes.md",
    "docs/manuscript_reporting_checklist.md",
    "docs/shared_database_update_runbook.md",
    "01_metadata/_workspace_capabilities/wgs_biological_question_matrix.tsv",
    "01_metadata/_workspace_capabilities/database_tool_registry.tsv",
    "01_metadata/_workspace_capabilities/future_agent_task_shortcuts.tsv",
    "01_metadata/_wgs_research/pipeline_tool_screen.tsv",
    "05_configs/nextflow_wgs_local.config",
    "09_scripts/run_bactopia.sh",
    "09_scripts/run_bacass.sh",
    "09_scripts/run_bactmap.sh",
    "09_scripts/05_generate_wgs_manuscript_assets.py",
    "09_scripts/06_audit_wgs_accessory_routes.py",
    "06_runs/_validation/commands/50_accessory_route_validation.sh",
    "06_runs/_validation/commands/51_defensefinder_route_validation.sh",
    "06_runs/_validation/commands/52_crispr_minced_validation.sh",
    "templates/figures/manuscript_figure_style.mplstyle",
]
REQUIRED_DIRS = [
    "00_raw",
    "01_metadata",
    "02_samplesheets",
    "03_databases",
    "04_workflows/nextflow_home",
    "04_workflows/work",
    "05_configs",
    "06_runs",
    "07_results",
    "08_reports",
    "09_scripts",
    "10_logs",
    "docs",
    "templates",
]
QUESTION_COLUMNS = {
    "question_id",
    "question_family",
    "biological_question",
    "input_required",
    "recommended_route",
    "pipeline_or_tool",
    "required_database",
    "primary_outputs",
    "readiness_status",
    "interpretation_limit",
}
REGISTRY_COLUMNS = {
    "asset_id",
    "asset_type",
    "status",
    "canonical_path",
    "discovered_path",
    "version_or_build",
    "biological_question",
    "input_required",
    "output_interpreted",
    "size_gb",
    "source_url",
    "license_or_reuse",
    "limitation",
    "next_action",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--shared-db-root", type=Path, default=Path("/mnt/storage/db"), help="Shared database root.")
    parser.add_argument("--no-write", action="store_true", help="Do not write reports.")
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_tsv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        return list(reader.fieldnames or []), list(reader)


def count_status(rows: list[dict[str, str]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        value = row.get(key, "")
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def path_size(path: Path) -> str:
    try:
        result = subprocess.run(["du", "-sh", str(path)], check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError):
        return "UNKNOWN"
    return result.stdout.split()[0] if result.stdout.split() else "UNKNOWN"


def write_reports(summary: dict[str, object], outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    json_path = outdir / "wgs_workspace_audit.json"
    md_path = outdir / "wgs_workspace_audit.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    lines = [
        "# WGS Workspace Audit",
        "",
        f"Status: `{summary['status']}`",
        f"Checked UTC: `{summary['checked_utc']}`",
        "",
        "## Counts",
        "",
        f"- Missing files: `{len(summary['missing_files'])}`",
        f"- Missing directories: `{len(summary['missing_dirs'])}`",
        f"- Missing commands: `{len(summary['missing_commands'])}`",
        f"- Question rows: `{summary['question_rows']}`",
        f"- Registry rows: `{summary['registry_rows']}`",
        "",
        "## Notes",
        "",
    ]
    for note in summary["notes"]:
        lines.append(f"- {note}")
    md_path.write_text("\n".join(lines) + "\n")


def main() -> int:
    args = parse_args()
    missing_files = [rel for rel in REQUIRED_FILES if not (ROOT / rel).exists()]
    missing_dirs = [rel for rel in REQUIRED_DIRS if not (ROOT / rel).is_dir()]
    missing_commands = [cmd for cmd in ("nextflow", "docker", "python3", "bash") if shutil.which(cmd) is None]

    question_path = ROOT / "01_metadata" / "_workspace_capabilities" / "wgs_biological_question_matrix.tsv"
    registry_path = ROOT / "01_metadata" / "_workspace_capabilities" / "database_tool_registry.tsv"
    question_headers, question_rows = read_tsv(question_path) if question_path.exists() else ([], [])
    registry_headers, registry_rows = read_tsv(registry_path) if registry_path.exists() else ([], [])
    question_column_missing = sorted(QUESTION_COLUMNS.difference(question_headers))
    registry_column_missing = sorted(REGISTRY_COLUMNS.difference(registry_headers))

    shared_link = ROOT / "03_databases" / "shared_db"
    notes: list[str] = []
    if shared_link.is_symlink():
        notes.append(f"shared_db symlink points to {shared_link.resolve(strict=False)}")
    else:
        notes.append("shared_db symlink is missing")
    if args.shared_db_root.exists():
        notes.append(f"shared DB root exists with observed size {path_size(args.shared_db_root)}")
    else:
        notes.append(f"shared DB root is missing: {args.shared_db_root}")

    registered_ready = [row for row in registry_rows if "READY" in row.get("status", "")]
    local_candidates = [row for row in registry_rows if "LOCAL_CANDIDATE" in row.get("status", "")]

    problems = (
        missing_files
        or missing_dirs
        or missing_commands
        or question_column_missing
        or registry_column_missing
        or not shared_link.is_symlink()
        or not args.shared_db_root.exists()
        or len(question_rows) < 20
    )
    status = "PASS" if not problems else "WARN"

    summary: dict[str, object] = {
        "status": status,
        "checked_utc": now_utc(),
        "root": str(ROOT),
        "shared_db_root": str(args.shared_db_root),
        "missing_files": missing_files,
        "missing_dirs": missing_dirs,
        "missing_commands": missing_commands,
        "question_rows": len(question_rows),
        "question_status_counts": count_status(question_rows, "readiness_status"),
        "question_column_missing": question_column_missing,
        "registry_rows": len(registry_rows),
        "registry_status_counts": count_status(registry_rows, "status"),
        "registry_column_missing": registry_column_missing,
        "registered_ready_assets": len(registered_ready),
        "local_candidate_assets": len(local_candidates),
        "notes": notes,
    }

    if not args.no_write:
        write_reports(summary, args.outdir)
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"STATUS\t{status}")
        for note in notes:
            print(f"NOTE\t{note}")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

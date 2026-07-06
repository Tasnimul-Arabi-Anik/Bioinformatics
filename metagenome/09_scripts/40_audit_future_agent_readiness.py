#!/usr/bin/env python3
"""Audit the concise future-agent setup entrypoints and capability matrices."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_consolidation"
CAPABILITY_DIR = ROOT / "01_metadata" / "_workspace_capabilities"

MATRIX_REQUIREMENTS = {
    "supported_analysis_matrix.tsv": [
        "capability_id",
        "input_or_goal",
        "ready_state",
        "first_route_or_tool",
        "version_or_pin",
        "database_or_reference",
        "path_or_sheet",
        "main_command_or_helper",
        "validation_evidence",
        "interpretation_gate",
        "next_action",
        "do_not_do",
    ],
    "database_tool_shortcuts.tsv": [
        "resource_id",
        "kind",
        "current_state",
        "version_or_build",
        "path_or_sheet",
        "use_when",
        "update_when",
        "do_not_do",
        "evidence",
    ],
    "future_agent_task_shortcuts.tsv": [
        "task",
        "read_first",
        "minimal_commands",
        "expected_output",
        "stop_or_gate",
    ],
}

ENTRYPOINT_REQUIREMENTS = {
    "AGENTS.md": [
        "docs/future_agent_quickstart.md",
        "01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv",
        "database_tool_shortcuts.tsv",
        "future_agent_task_shortcuts.tsv",
    ],
    "README.md": [
        "docs/future_agent_quickstart.md",
        "01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv",
        "01_metadata/_workspace_capabilities/database_tool_shortcuts.tsv",
        "01_metadata/_workspace_capabilities/future_agent_task_shortcuts.tsv",
    ],
    "docs/future_agent_runbook.md": [
        "docs/future_agent_quickstart.md",
        "01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv",
        "01_metadata/_workspace_capabilities/database_tool_shortcuts.tsv",
        "01_metadata/_workspace_capabilities/future_agent_task_shortcuts.tsv",
    ],
    "docs/command_index.md": [
        "docs/future_agent_quickstart.md",
        "01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv",
        "01_metadata/_workspace_capabilities/database_tool_shortcuts.tsv",
        "01_metadata/_workspace_capabilities/future_agent_task_shortcuts.tsv",
        "09_scripts/40_audit_future_agent_readiness.py",
    ],
    "docs/analysis_routes.md": [
        "01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv",
        "01_metadata/_workspace_capabilities/database_tool_shortcuts.tsv",
    ],
    "docs/comprehensive_metagenome_build_plan.md": [
        "docs/future_agent_quickstart.md",
        "01_metadata/_workspace_capabilities/",
    ],
}

REQUIRED_QUICKSTART_FRAGMENTS = [
    "Do not keep running datasets or installing databases for volume",
    "Current Default Next Step",
    "If no real project, named validation target, or named publication upgrade exists, stop setup",
    "/mnt/storage/db",
    "Default Flow For A Real Project",
    "Overengineering Guard",
    "docs/manuscript_reporting_checklist.md",
    "08_reports/workspace_consolidation/future_agent_no_download_dry_run_20260705.md",
]

NO_DOWNLOAD_DRY_RUN_REPORT = (
    ROOT / "08_reports" / "workspace_consolidation" / "future_agent_no_download_dry_run_20260705.md"
)

REQUIRED_NO_DOWNLOAD_DRY_RUN_FRAGMENTS = [
    "Status: `PASS_WITH_EXPECTED_GATES`",
    "No files were downloaded. No Nextflow pipeline was launched.",
    "Choose next practical step",
    "python3 09_scripts/40_audit_future_agent_readiness.py --json",
    "python3 09_scripts/24_audit_project_blueprint.py --project _blueprint_demo --json",
    "python3 09_scripts/05_project_readiness_audit.py --project _blueprint_demo --json",
    "The readiness command is expected to exit non-zero",
    "Error: `no_project_rows`",
    "If there is no selected real project or named upgrade, stop expanding setup",
]

REQUIRED_TASK_SHORTCUTS = {
    "Verify future-agent no-download handoff": {
        "read_first": [
            "docs/future_agent_quickstart.md",
            "08_reports/workspace_consolidation/future_agent_no_download_dry_run_20260705.md",
        ],
        "minimal_commands": [
            "python3 09_scripts/40_audit_future_agent_readiness.py --json",
            "python3 09_scripts/24_audit_project_blueprint.py --project _blueprint_demo --json",
            "python3 09_scripts/05_project_readiness_audit.py --project _blueprint_demo --json",
        ],
        "expected_output": [
            "Future-agent readiness PASS",
            "blueprint_demo WARN",
            "no_project_rows",
        ],
        "stop_or_gate": [
            "Do not convert the demo into a real project",
            "no-download handoff behavior",
        ],
    },
    "Choose next practical step": {
        "read_first": [
            "docs/future_agent_quickstart.md",
            "08_reports/workspace_consolidation/comprehensive_workspace_readiness.md",
        ],
        "minimal_commands": [
            "python3 09_scripts/33_audit_comprehensive_workspace_readiness.py --json",
            "01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv",
            "01_metadata/_workspace_capabilities/future_agent_task_shortcuts.tsv",
        ],
        "expected_output": [
            "Current status",
            "warning gates",
            "selected route/database shortcut",
        ],
        "stop_or_gate": [
            "If no real project",
            "named validation target",
            "named publication upgrade",
            "stop setup",
        ],
    },
}

LOCAL_PREFIXES = (
    "00_raw/",
    "01_metadata/",
    "02_samplesheets/",
    "03_databases/",
    "04_workflows/",
    "05_configs/",
    "06_runs/",
    "07_results/",
    "08_reports/",
    "09_scripts/",
    "10_logs/",
    "docs/",
    "templates/",
)

READY_TOKENS = (
    "READY",
    "MOCK_ONLY",
    "STAGED",
    "COPIED",
    "PROMOTED",
    "LINKED",
    "LOCAL_LINKED",
    "VERIFIED",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate future-agent quickstart docs and capability matrices without running analyses."
    )
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--json", action="store_true", help="Print JSON report to stdout.")
    return parser.parse_args()


def add_issue(issues: list[dict[str, str]], severity: str, code: str, item: str, message: str) -> None:
    issues.append({"severity": severity, "code": code, "item": item, "message": message})


def read_tsv(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        rows = [dict(row) for row in reader]
        return rows, list(reader.fieldnames or [])


def is_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    return (
        not lowered
        or lowered in {"na", "n/a", "tbd", "none", "not_applicable"}
        or "<" in value
        or ">" in value
        or value.startswith("No validated")
    )


def local_ref_exists(value: str) -> bool:
    if value.startswith("/"):
        return Path(value).exists()
    return (ROOT / value).exists()


def looks_like_local_ref(value: str) -> bool:
    if value.startswith("/mnt/storage/") or value.startswith(str(ROOT)):
        return True
    if value in {"README.md", "AGENTS.md", "smoke_test.sh"}:
        return True
    return value.startswith(LOCAL_PREFIXES)


def split_refs(value: str) -> list[str]:
    refs: list[str] = []
    for raw in re.split(r"[;\s]+", value):
        item = raw.strip().strip("`'\",()[]")
        if not item or item.startswith(("http://", "https://")):
            continue
        item = item.rstrip(":,.")
        if looks_like_local_ref(item):
            refs.append(item)
    return refs


def validate_entrypoint_docs(issues: list[dict[str, str]]) -> None:
    quickstart = ROOT / "docs" / "future_agent_quickstart.md"
    if not quickstart.exists():
        add_issue(issues, "ERROR", "missing_quickstart", str(quickstart.relative_to(ROOT)), "future-agent quickstart is missing")
    else:
        text = quickstart.read_text()
        for fragment in REQUIRED_QUICKSTART_FRAGMENTS:
            if fragment not in text:
                add_issue(
                    issues,
                    "ERROR",
                    "quickstart_missing_fragment",
                    "docs/future_agent_quickstart.md",
                    f"missing required guidance: {fragment}",
                )

    for relative_path, fragments in ENTRYPOINT_REQUIREMENTS.items():
        path = ROOT / relative_path
        if not path.exists():
            add_issue(issues, "ERROR", "missing_entrypoint", relative_path, "entrypoint file is missing")
            continue
        text = path.read_text()
        for fragment in fragments:
            if fragment not in text:
                add_issue(
                    issues,
                    "ERROR",
                    "entrypoint_missing_link",
                    relative_path,
                    f"missing link/guidance: {fragment}",
                )


def validate_no_download_dry_run_report(issues: list[dict[str, str]]) -> None:
    relative = str(NO_DOWNLOAD_DRY_RUN_REPORT.relative_to(ROOT))
    if not NO_DOWNLOAD_DRY_RUN_REPORT.exists():
        add_issue(
            issues,
            "ERROR",
            "missing_no_download_handoff_report",
            relative,
            "future-agent no-download handoff evidence report is missing",
        )
        return

    text = NO_DOWNLOAD_DRY_RUN_REPORT.read_text()
    for fragment in REQUIRED_NO_DOWNLOAD_DRY_RUN_FRAGMENTS:
        if fragment not in text:
            add_issue(
                issues,
                "ERROR",
                "no_download_handoff_missing_fragment",
                relative,
                f"missing required dry-run evidence: {fragment}",
            )


def validate_matrix(path: Path, required_columns: list[str], issues: list[dict[str, str]]) -> list[dict[str, str]]:
    if not path.exists():
        add_issue(issues, "ERROR", "missing_matrix", str(path.relative_to(ROOT)), "capability matrix is missing")
        return []

    rows, columns = read_tsv(path)
    missing = [column for column in required_columns if column not in columns]
    if missing:
        add_issue(
            issues,
            "ERROR",
            "matrix_missing_columns",
            str(path.relative_to(ROOT)),
            "missing columns: " + ", ".join(missing),
        )
    if not rows:
        add_issue(issues, "ERROR", "empty_matrix", str(path.relative_to(ROOT)), "matrix has no rows")
    return rows


def row_id(row: dict[str, str]) -> str:
    for key in ("capability_id", "resource_id", "task"):
        if row.get(key):
            return row[key]
    return "unknown"


def is_ready_state(row: dict[str, str]) -> bool:
    state = row.get("ready_state") or row.get("current_state") or ""
    return any(token in state for token in READY_TOKENS)


def validate_unique_ids(matrix_name: str, rows: list[dict[str, str]], issues: list[dict[str, str]]) -> None:
    ids = [row_id(row) for row in rows]
    counts = Counter(ids)
    for item, count in counts.items():
        if item != "unknown" and count > 1:
            add_issue(issues, "ERROR", "duplicate_matrix_id", matrix_name, f"duplicate id {item}")


def validate_local_references(matrix_name: str, rows: list[dict[str, str]], issues: list[dict[str, str]]) -> None:
    for row in rows:
        ident = row_id(row)
        fields_to_scan = [
            "path_or_sheet",
            "main_command_or_helper",
            "validation_evidence",
            "evidence",
            "read_first",
            "minimal_commands",
        ]
        for field in fields_to_scan:
            value = row.get(field, "")
            for ref in split_refs(value):
                if is_placeholder(ref):
                    continue
                if not local_ref_exists(ref):
                    severity = "ERROR" if field in {"path_or_sheet", "read_first"} and is_ready_state(row) else "WARN"
                    add_issue(
                        issues,
                        severity,
                        "missing_local_reference",
                        f"{matrix_name}:{ident}:{field}",
                        f"referenced local path does not exist: {ref}",
                    )


def validate_ready_rows(rows: list[dict[str, str]], issues: list[dict[str, str]]) -> None:
    for row in rows:
        if not is_ready_state(row):
            continue
        ident = row_id(row)
        path_value = row.get("path_or_sheet", "")
        if not path_value or path_value == "NA":
            add_issue(issues, "WARN", "ready_row_without_path", ident, "ready/gated row has no path_or_sheet")
            continue
        concrete_refs = [ref for ref in split_refs(path_value) if not is_placeholder(ref)]
        if concrete_refs and not any(local_ref_exists(ref) for ref in concrete_refs):
            add_issue(
                issues,
                "ERROR",
                "ready_row_path_missing",
                ident,
                "none of the concrete ready row path_or_sheet references exist: " + "; ".join(concrete_refs),
            )


def validate_required_task_shortcuts(rows: list[dict[str, str]], issues: list[dict[str, str]]) -> None:
    by_task = {row.get("task", ""): row for row in rows}
    for task, field_fragments in REQUIRED_TASK_SHORTCUTS.items():
        row = by_task.get(task)
        if row is None:
            add_issue(
                issues,
                "ERROR",
                "missing_required_task_shortcut",
                task,
                "required future-agent task shortcut row is missing",
            )
            continue
        for field, fragments in field_fragments.items():
            value = row.get(field, "")
            for fragment in fragments:
                if fragment not in value:
                    add_issue(
                        issues,
                        "ERROR",
                        "task_shortcut_missing_fragment",
                        f"{task}:{field}",
                        f"missing required shortcut guidance: {fragment}",
                    )


def write_reports(report: dict[str, object], outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    json_path = outdir / "future_agent_readiness_audit.json"
    md_path = outdir / "future_agent_readiness_audit.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n")

    summary = report["summary"]
    issues = report["issues"]
    with md_path.open("w") as handle:
        handle.write("# Future Agent Readiness Audit\n\n")
        handle.write(f"Status: `{summary['status']}`\n\n")
        handle.write(f"Timestamp UTC: `{summary['timestamp_utc']}`\n\n")
        handle.write(f"Matrix rows: `{summary['matrix_row_count']}`\n\n")
        handle.write(f"Ready/gated rows: `{summary['ready_or_gated_row_count']}`\n\n")
        handle.write(f"Errors: `{summary['error_count']}`\n\n")
        handle.write(f"Warnings: `{summary['warning_count']}`\n\n")
        handle.write("## Issues\n\n")
        if not issues:
            handle.write("No issues found.\n")
        else:
            handle.write("| Severity | Code | Item | Message |\n")
            handle.write("| --- | --- | --- | --- |\n")
            for issue in issues:
                handle.write(
                    f"| {issue['severity']} | `{issue['code']}` | `{issue['item']}` | "
                    f"{issue['message']} |\n"
                )


def main() -> int:
    args = parse_args()
    issues: list[dict[str, str]] = []
    validate_entrypoint_docs(issues)
    validate_no_download_dry_run_report(issues)

    matrix_rows: dict[str, list[dict[str, str]]] = {}
    for name, columns in MATRIX_REQUIREMENTS.items():
        rows = validate_matrix(CAPABILITY_DIR / name, columns, issues)
        matrix_rows[name] = rows
        validate_unique_ids(name, rows, issues)
        validate_local_references(name, rows, issues)

    validate_ready_rows(matrix_rows.get("supported_analysis_matrix.tsv", []), issues)
    validate_ready_rows(matrix_rows.get("database_tool_shortcuts.tsv", []), issues)
    validate_required_task_shortcuts(matrix_rows.get("future_agent_task_shortcuts.tsv", []), issues)

    error_count = sum(1 for issue in issues if issue["severity"] == "ERROR")
    warning_count = sum(1 for issue in issues if issue["severity"] == "WARN")
    status = "FAIL" if error_count else "PASS_WITH_LIMITATIONS" if warning_count else "PASS"
    matrix_row_count = sum(len(rows) for rows in matrix_rows.values())
    ready_count = sum(1 for rows in matrix_rows.values() for row in rows if is_ready_state(row))
    report = {
        "summary": {
            "status": status,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "quickstart": str(ROOT / "docs" / "future_agent_quickstart.md"),
            "capability_dir": str(CAPABILITY_DIR),
            "matrix_count": len(MATRIX_REQUIREMENTS),
            "matrix_row_count": matrix_row_count,
            "ready_or_gated_row_count": ready_count,
            "error_count": error_count,
            "warning_count": warning_count,
            "outdir": str(args.outdir),
        },
        "issues": issues,
    }
    write_reports(report, args.outdir)
    if args.json:
        print(json.dumps(report, indent=2))
    return 1 if error_count else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Audit a metagenomics project blueprint before real workflow execution."""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


ROOT_DIR = Path(__file__).resolve().parents[1]
PROJECT_RE = re.compile(r"[A-Za-z0-9._-]+")
REQUIRED_MASTER_COLUMNS = [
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
REQUIRED_ROUTES = {
    "shotgun_taxonomy",
    "shotgun_mag",
    "amplicon",
    "functional_screening",
    "longread_support",
}
ENABLED_VALUES = {"yes", "no", "manual"}
DECISION_STATUSES = {"ready", "planned", "needs_decision", "deferred", "blocked", "not_applicable"}
METHOD_STATUSES = {
    "ready",
    "ready_with_limitations",
    "planned",
    "needs_decision",
    "deferred",
    "blocked",
    "not_applicable",
}
REQUIRED_METHODS_COLUMNS = ["section", "item", "status", "evidence_path", "notes"]
REQUIRED_METHOD_ITEMS = {
    "biological_question",
    "sample_groups",
    "reporting_standard_choice",
    "required_columns",
    "mixs_contextual_metadata",
    "controls_and_batches",
    "raw_data_locations",
    "database_version",
    "commands_and_logs",
    "data_code_protocol_availability",
    "claim_traceability",
    "limitations",
}
SELECTED_VALUES = {"yes", "no", "candidate", "deferred"}
ASSERTION_STATUSES = {"pending", "pass", "pass_with_limitations", "fail", "blocked", "not_applicable"}
COMPLETED_RUN_STATUSES = {"pass", "pass_with_limitations", "fail", "blocked"}
ISSUE_ORDER = {"ERROR": 0, "WARN": 1, "INFO": 2}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit project blueprint manifests, command stubs, methods checklist, metadata columns, and disk gates."
    )
    parser.add_argument("--project", required=True, help="Project name to audit.")
    parser.add_argument(
        "--outdir",
        help="Audit report directory. Defaults to 08_reports/project_blueprints/<project>.",
    )
    parser.add_argument(
        "--max-workspace-gb",
        type=int,
        default=500,
        help="Fail if current workspace usage is at or above this cap.",
    )
    parser.add_argument("--json", action="store_true", help="Print the JSON audit result to stdout.")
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


def is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https", "ftp", "s3", "gs"}


def workspace_usage_gb() -> int | None:
    try:
        result = subprocess.run(
            ["du", "-s", "-BG", str(ROOT_DIR)],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    value = result.stdout.split()[0].rstrip("G")
    return int(value) if value.isdigit() else None


def read_tsv(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        rows = [{key: (value or "").strip() for key, value in row.items()} for row in reader]
        return rows, list(reader.fieldnames or [])


def read_csv_header_and_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), [{key: (value or "").strip() for key, value in row.items()} for row in reader]


class Audit:
    def __init__(self, project: str, outdir: Path, max_workspace_gb: int) -> None:
        self.project = project
        self.outdir = outdir
        self.max_workspace_gb = max_workspace_gb
        self.issues: list[dict[str, str]] = []
        self.summary: dict[str, object] = {
            "project": project,
            "timestamp_utc": now_utc(),
            "workspace": str(ROOT_DIR),
            "checked_files": [],
        }
        self.metadata_dir = ROOT_DIR / "01_metadata" / project
        self.run_dir = ROOT_DIR / "06_runs" / project

    def add_issue(self, severity: str, code: str, message: str, path: Path | str = "", route: str = "") -> None:
        self.issues.append(
            {
                "severity": severity,
                "code": code,
                "route": route,
                "path": rel(path) if isinstance(path, Path) else str(path),
                "message": message,
            }
        )

    def status(self) -> str:
        if any(issue["severity"] == "ERROR" for issue in self.issues):
            return "FAIL"
        if any(issue["severity"] == "WARN" for issue in self.issues):
            return "WARN"
        return "PASS"

    def require_file(self, path: Path, description: str, *, executable: bool = False) -> bool:
        self.summary["checked_files"].append(rel(path))  # type: ignore[index]
        if not path.exists():
            self.add_issue("ERROR", "missing_file", f"Missing {description}.", path)
            return False
        if not path.is_file():
            self.add_issue("ERROR", "not_file", f"{description} is not a file.", path)
            return False
        if path.stat().st_size == 0:
            self.add_issue("ERROR", "empty_file", f"{description} is empty.", path)
            return False
        if executable and not path.stat().st_mode & 0o111:
            self.add_issue("WARN", "not_executable", f"{description} should be executable.", path)
        return True

    def audit_disk(self) -> None:
        usage = workspace_usage_gb()
        self.summary["workspace_usage_gb"] = usage
        self.summary["workspace_cap_gb"] = self.max_workspace_gb
        if usage is None:
            self.add_issue("WARN", "workspace_usage_unknown", "Could not determine workspace disk usage.")
        elif usage >= self.max_workspace_gb:
            self.add_issue(
                "ERROR",
                "workspace_cap_reached",
                f"Workspace usage is {usage} GB, at or above the {self.max_workspace_gb} GB cap.",
            )

    def audit_metadata(self) -> None:
        path = self.metadata_dir / "master_metadata.csv"
        if not self.require_file(path, "master metadata CSV"):
            return
        try:
            header, rows = read_csv_header_and_rows(path)
        except csv.Error as exc:
            self.add_issue("ERROR", "metadata_parse_error", f"Could not parse master metadata CSV: {exc}", path)
            return
        missing = [column for column in REQUIRED_MASTER_COLUMNS if column not in header]
        extra = [column for column in header if column not in REQUIRED_MASTER_COLUMNS]
        if missing:
            self.add_issue("ERROR", "metadata_missing_columns", f"Missing metadata columns: {', '.join(missing)}", path)
        if extra:
            self.add_issue("INFO", "metadata_extra_columns", f"Extra metadata columns are present: {', '.join(extra)}", path)
        if not rows:
            self.add_issue("WARN", "metadata_no_rows", "Master metadata has headers but no samples yet.", path)
        else:
            mismatches = sorted({row.get("project", "") for row in rows if row.get("project", "") != self.project})
            if mismatches:
                self.add_issue(
                    "WARN",
                    "metadata_project_mismatch",
                    f"Rows include project values other than {self.project}: {', '.join(mismatches)}",
                    path,
                )
        self.summary["metadata_rows"] = len(rows)

    def audit_routes(self) -> dict[str, dict[str, str]]:
        path = self.metadata_dir / "project_route_decisions.tsv"
        routes: dict[str, dict[str, str]] = {}
        if not self.require_file(path, "project route decisions TSV"):
            return routes
        rows, header = read_tsv(path)
        required_columns = [
            "route",
            "enabled",
            "priority",
            "input_type",
            "biological_question",
            "primary_pipeline",
            "version",
            "profile",
            "first_run_scope",
            "required_inputs",
            "database_or_reference",
            "decision_status",
            "blocking_reason",
        ]
        missing = [column for column in required_columns if column not in header]
        if missing:
            self.add_issue("ERROR", "route_missing_columns", f"Missing route columns: {', '.join(missing)}", path)
            return routes
        seen = Counter(row.get("route", "") for row in rows)
        for route, count in seen.items():
            if route and count > 1:
                self.add_issue("ERROR", "duplicate_route", f"Duplicate route row: {route}", path, route)
        for route in REQUIRED_ROUTES - set(seen):
            self.add_issue("ERROR", "missing_route", f"Required route is missing: {route}", path, route)
        enabled_count = 0
        for row in rows:
            route = row.get("route", "")
            if not route:
                self.add_issue("ERROR", "blank_route", "Route row has a blank route name.", path)
                continue
            routes[route] = row
            enabled = row.get("enabled", "").lower()
            decision_status = row.get("decision_status", "").lower()
            if enabled not in ENABLED_VALUES:
                self.add_issue("ERROR", "bad_enabled_value", f"Route {route} has invalid enabled value: {enabled}", path, route)
            if decision_status not in DECISION_STATUSES:
                self.add_issue(
                    "ERROR",
                    "bad_decision_status",
                    f"Route {route} has invalid decision_status: {decision_status}",
                    path,
                    route,
                )
            if enabled == "yes":
                enabled_count += 1
                for column in ("biological_question", "primary_pipeline", "version", "required_inputs", "database_or_reference"):
                    if not row.get(column, ""):
                        self.add_issue("ERROR", "enabled_route_missing_context", f"Enabled route {route} is missing {column}.", path, route)
                if decision_status == "blocked":
                    self.add_issue("ERROR", "enabled_route_blocked", f"Enabled route {route} is marked blocked.", path, route)
                if decision_status in {"needs_decision", "deferred"}:
                    self.add_issue(
                        "WARN",
                        "enabled_route_needs_decision",
                        f"Enabled route {route} still needs a documented decision before execution.",
                        path,
                        route,
                    )
            if enabled == "manual" and not row.get("blocking_reason", "") and decision_status in {"deferred", "blocked"}:
                self.add_issue(
                    "WARN",
                    "manual_route_reason_missing",
                    f"Manual route {route} should explain why it is deferred or blocked.",
                    path,
                    route,
                )
            priority = row.get("priority", "")
            if priority and not priority.isdigit():
                self.add_issue("WARN", "priority_not_integer", f"Route {route} priority is not an integer: {priority}", path, route)
        if enabled_count == 0:
            self.add_issue("WARN", "no_enabled_routes", "No route is enabled yet.", path)
        self.summary["enabled_routes"] = enabled_count
        return routes

    def audit_databases(self, routes: dict[str, dict[str, str]]) -> None:
        path = self.metadata_dir / "database_decision_manifest.tsv"
        if not self.require_file(path, "database decision manifest TSV"):
            return
        rows, header = read_tsv(path)
        required_columns = [
            "route",
            "database_role",
            "selected",
            "database_name",
            "version_or_build",
            "path_or_url",
            "source",
            "source_url",
            "expected_size_gb",
            "input_required",
            "interpreted_output",
            "read_length_or_marker",
            "license_or_reuse",
            "checksum",
            "status",
            "biological_reason",
            "known_limitations",
        ]
        missing = [column for column in required_columns if column not in header]
        if missing:
            self.add_issue("ERROR", "database_missing_columns", f"Missing database columns: {', '.join(missing)}", path)
            return
        selected_by_route: dict[str, int] = {}
        selected_required = [
            "database_name",
            "version_or_build",
            "path_or_url",
            "source",
            "source_url",
            "expected_size_gb",
            "input_required",
            "interpreted_output",
            "biological_reason",
            "license_or_reuse",
            "known_limitations",
        ]
        candidate_gate_columns = [
            "source_url",
            "expected_size_gb",
            "input_required",
            "interpreted_output",
            "license_or_reuse",
            "known_limitations",
        ]
        unresolved_size_values = {"unknown", "tbd", "large", "record_before_use", "record_release_before_use"}
        for row in rows:
            route = row.get("route", "")
            selected = row.get("selected", "").lower()
            status = row.get("status", "").lower()
            if selected not in SELECTED_VALUES:
                self.add_issue("ERROR", "bad_selected_value", f"Database row has invalid selected value: {selected}", path, route)
            if status not in DECISION_STATUSES:
                self.add_issue("ERROR", "bad_database_status", f"Database row has invalid status: {status}", path, route)
            if selected == "yes":
                selected_by_route[route] = selected_by_route.get(route, 0) + 1
                for column in selected_required:
                    if not row.get(column, ""):
                        self.add_issue("ERROR", "selected_database_missing_context", f"Selected database for {route} is missing {column}.", path, route)
                expected_size = row.get("expected_size_gb", "").strip().lower()
                if expected_size in unresolved_size_values:
                    self.add_issue(
                        "WARN",
                        "selected_database_size_unresolved",
                        f"Selected database for {route} has unresolved expected_size_gb: {row.get('expected_size_gb', '')}.",
                        path,
                        route,
                    )
                target = row.get("path_or_url", "")
                if target and not is_url(target):
                    if "_validation" in target or "mock_validation" in target:
                        self.add_issue(
                            "WARN",
                            "validation_database_for_real_project",
                            f"Selected database path looks like validation data: {target}",
                            path,
                            route,
                        )
                    target_path = (ROOT_DIR / target).resolve() if not Path(target).expanduser().is_absolute() else Path(target).expanduser()
                    if not target_path.exists():
                        self.add_issue(
                            "WARN",
                            "selected_database_path_missing",
                            f"Selected database path does not exist yet: {target_path}",
                            path,
                            route,
                        )
            elif selected == "candidate":
                for column in candidate_gate_columns:
                    if not row.get(column, ""):
                        self.add_issue("WARN", "candidate_database_missing_context", f"Candidate database for {route} is missing {column}.", path, route)
        for route, row in routes.items():
            if row.get("enabled", "").lower() == "yes" and selected_by_route.get(route, 0) == 0:
                self.add_issue(
                    "WARN",
                    "enabled_route_no_selected_database",
                    f"Enabled route {route} has no selected database/reference row yet.",
                    path,
                    route,
                )
        self.summary["database_rows"] = len(rows)
        self.summary["selected_database_routes"] = sorted(selected_by_route)

    def audit_methods_checklist(self) -> None:
        path = self.metadata_dir / "project_methods_checklist.tsv"
        if not self.require_file(path, "project methods checklist TSV"):
            return
        rows, header = read_tsv(path)
        missing = [column for column in REQUIRED_METHODS_COLUMNS if column not in header]
        if missing:
            self.add_issue("ERROR", "methods_checklist_missing_columns", f"Missing methods checklist columns: {', '.join(missing)}", path)
            return
        if not rows:
            self.add_issue("WARN", "methods_checklist_no_rows", "Project methods checklist has headers but no checklist rows.", path)

        item_counts = Counter(row.get("item", "") for row in rows)
        for item, count in item_counts.items():
            if item and count > 1:
                self.add_issue("ERROR", "duplicate_methods_item", f"Duplicate methods checklist item: {item}", path)
        for item in sorted(REQUIRED_METHOD_ITEMS - set(item_counts)):
            self.add_issue("WARN", "methods_checklist_missing_core_item", f"Missing core methods checklist item: {item}", path)

        status_counts: Counter[str] = Counter()
        open_gate_items: list[str] = []
        for row in rows:
            item = row.get("item", "")
            status = row.get("status", "").lower()
            evidence = row.get("evidence_path", "")
            notes = row.get("notes", "")
            status_counts[status or "blank"] += 1
            if not item:
                self.add_issue("ERROR", "blank_methods_item", "Methods checklist row has a blank item.", path)
            if status not in METHOD_STATUSES:
                self.add_issue("ERROR", "bad_methods_status", f"Checklist item {item or '<blank>'} has invalid status: {status}", path)
                continue
            if status == "not_applicable":
                if not notes:
                    self.add_issue("WARN", "methods_checklist_notes_missing", f"Not-applicable checklist item {item} should explain why.", path)
            else:
                if not evidence:
                    self.add_issue("WARN", "methods_checklist_evidence_missing", f"Checklist item {item} is missing evidence_path.", path)
                if not notes:
                    self.add_issue("WARN", "methods_checklist_notes_missing", f"Checklist item {item} is missing notes.", path)
            if status in {"needs_decision", "blocked"}:
                open_gate_items.append(item or "<blank>")
            if evidence and status in {"ready", "ready_with_limitations"}:
                for target in (part.strip() for part in evidence.split(";") if part.strip()):
                    if "<project>" in target or is_url(target):
                        continue
                    target_path = Path(target).expanduser()
                    if not target_path.is_absolute():
                        target_path = ROOT_DIR / target_path
                    if not target_path.exists():
                        self.add_issue(
                            "WARN",
                            "methods_checklist_evidence_path_missing",
                            f"Checklist item {item} points to missing evidence path: {target}",
                            path,
                        )
        if open_gate_items:
            shown = ", ".join(open_gate_items[:8])
            suffix = "" if len(open_gate_items) <= 8 else f", plus {len(open_gate_items) - 8} more"
            self.add_issue(
                "WARN",
                "methods_checklist_has_open_gates",
                f"Methods checklist still has {len(open_gate_items)} open decision gate(s): {shown}{suffix}.",
                path,
            )
        self.summary["methods_checklist_rows"] = len(rows)
        self.summary["methods_checklist_status_counts"] = dict(sorted(status_counts.items()))
        self.summary["methods_checklist_open_gate_count"] = len(open_gate_items)

    def audit_run_manifest(self) -> None:
        path = self.run_dir / "project_run_manifest.tsv"
        if not self.require_file(path, "project run manifest TSV"):
            return
        rows, header = read_tsv(path)
        required_columns = [
            "run_id",
            "route",
            "pipeline",
            "version",
            "input_sheet",
            "outdir",
            "profile",
            "command_file",
            "assertion_command",
            "assertion_output",
            "assertion_status",
            "reporting_gate",
            "status",
        ]
        missing = [column for column in required_columns if column not in header]
        if missing:
            self.add_issue("ERROR", "run_manifest_missing_columns", f"Missing run manifest columns: {', '.join(missing)}", path)
            return
        if not rows:
            self.add_issue("WARN", "run_manifest_no_rows", "Project run manifest has no planned runs.", path)
        for row in rows:
            command = row.get("command_file", "").replace("<project>", self.project)
            if command:
                command_path = ROOT_DIR / command
                if not command_path.exists():
                    self.add_issue("WARN", "run_manifest_command_missing", f"Command file listed in manifest does not exist: {command}", path, row.get("route", ""))
            assertion_command = row.get("assertion_command", "").replace("<project>", self.project)
            assertion_status = row.get("assertion_status", "").lower()
            run_status = row.get("status", "").lower()
            reporting_gate = row.get("reporting_gate", "")
            if assertion_status not in ASSERTION_STATUSES:
                self.add_issue(
                    "ERROR",
                    "bad_assertion_status",
                    f"Run {row.get('run_id', '<blank>')} has invalid assertion_status: {row.get('assertion_status', '')}",
                    path,
                    row.get("route", ""),
                )
            if assertion_command:
                assertion_path = ROOT_DIR / assertion_command
                if not assertion_path.exists():
                    self.add_issue(
                        "WARN",
                        "run_manifest_assertion_command_missing",
                        f"Assertion command listed in manifest does not exist: {assertion_command}",
                        path,
                        row.get("route", ""),
                    )
            else:
                self.add_issue(
                    "WARN",
                    "run_manifest_assertion_command_missing",
                    f"Run {row.get('run_id', '<blank>')} has no assertion command recorded.",
                    path,
                    row.get("route", ""),
                )
            if not row.get("assertion_output", ""):
                self.add_issue(
                    "WARN",
                    "run_manifest_assertion_output_missing",
                    f"Run {row.get('run_id', '<blank>')} has no assertion output path recorded.",
                    path,
                    row.get("route", ""),
                )
            if not reporting_gate:
                self.add_issue(
                    "WARN",
                    "run_manifest_reporting_gate_missing",
                    f"Run {row.get('run_id', '<blank>')} has no reporting gate recorded.",
                    path,
                    row.get("route", ""),
                )
            if run_status in COMPLETED_RUN_STATUSES and assertion_status == "pending":
                self.add_issue(
                    "WARN",
                    "completed_run_assertion_pending",
                    f"Run {row.get('run_id', '<blank>')} is marked {row.get('status', '')} but assertion_status is pending.",
                    path,
                    row.get("route", ""),
                )
        self.summary["run_manifest_rows"] = len(rows)

    def audit_command_stubs(self) -> None:
        command_dir = self.run_dir / "commands"
        if not command_dir.exists():
            self.add_issue("ERROR", "missing_command_dir", "Missing project command directory.", command_dir)
            return
        expected = [
            "00_blueprint_audit.sh",
            "01_readiness_audit.sh",
            "02_write_samplesheets.sh",
            "10_taxprofiler_pilot.sh",
            "11_taxprofiler_assert.sh",
            "20_mag_run.sh",
            "21_mag_assert.sh",
            "30_ampliseq_run.sh",
            "31_ampliseq_assert.sh",
            "40_funcscan_run.sh",
            "41_funcscan_assert.sh",
        ]
        for name in expected:
            self.require_file(command_dir / name, f"command stub {name}", executable=True)

    def write_reports(self) -> dict[str, object]:
        self.outdir.mkdir(parents=True, exist_ok=True)
        self.issues.sort(key=lambda issue: (ISSUE_ORDER.get(issue["severity"], 9), issue["code"], issue["route"]))
        result = {
            **self.summary,
            "status": self.status(),
            "issues": self.issues,
            "issue_counts": dict(Counter(issue["severity"] for issue in self.issues)),
        }
        json_path = self.outdir / "blueprint_audit.json"
        md_path = self.outdir / "blueprint_audit.md"
        tsv_path = self.outdir / "blueprint_issues.tsv"
        json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        with tsv_path.open("w", encoding="utf-8", newline="") as handle:
            fieldnames = ["severity", "code", "route", "path", "message"]
            writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t", lineterminator="\n")
            writer.writeheader()
            writer.writerows(self.issues)
        lines = [
            f"# Project Blueprint Audit: {self.project}",
            "",
            f"- Status: `{result['status']}`",
            f"- Timestamp UTC: `{result['timestamp_utc']}`",
            f"- Workspace usage GB: `{result.get('workspace_usage_gb')}`",
            f"- Workspace cap GB: `{result.get('workspace_cap_gb')}`",
            f"- Metadata rows: `{result.get('metadata_rows', 0)}`",
            f"- Enabled routes: `{result.get('enabled_routes', 0)}`",
            f"- Methods checklist rows: `{result.get('methods_checklist_rows', 0)}`",
            f"- Methods checklist status counts: `{result.get('methods_checklist_status_counts', {})}`",
            f"- Methods checklist open gates: `{result.get('methods_checklist_open_gate_count', 0)}`",
            "",
            "## Issues",
            "",
        ]
        if self.issues:
            for issue in self.issues:
                route = f" `{issue['route']}`" if issue["route"] else ""
                path = f" ({issue['path']})" if issue["path"] else ""
                lines.append(f"- `{issue['severity']}` `{issue['code']}`{route}{path}: {issue['message']}")
        else:
            lines.append("No issues found.")
        lines.append("")
        lines.append("## Next")
        lines.append("")
        if result["status"] == "FAIL":
            lines.append("Fix blocking blueprint errors before generating samplesheets or launching pipelines.")
        elif result["status"] == "WARN":
            lines.append("Resolve or explicitly accept warnings before launching real analyses.")
        else:
            lines.append("Run the project readiness audit, then generate samplesheets if metadata paths are valid.")
        md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        result["report_paths"] = {
            "json": rel(json_path),
            "markdown": rel(md_path),
            "issues_tsv": rel(tsv_path),
        }
        return result

    def run(self) -> dict[str, object]:
        if not valid_project_name(self.project):
            self.add_issue("ERROR", "bad_project_name", f"Invalid project name: {self.project!r}")
            return self.write_reports()
        self.audit_disk()
        self.audit_metadata()
        routes = self.audit_routes()
        self.audit_databases(routes)
        self.audit_methods_checklist()
        self.audit_run_manifest()
        self.audit_command_stubs()
        return self.write_reports()


def main() -> int:
    args = parse_args()
    outdir = Path(args.outdir).expanduser() if args.outdir else ROOT_DIR / "08_reports" / "project_blueprints" / args.project
    if not outdir.is_absolute():
        outdir = ROOT_DIR / outdir
    audit = Audit(args.project.strip(), outdir, args.max_workspace_gb)
    result = audit.run()
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"{result['status']}: project blueprint audit for {args.project}")
        for issue in result["issues"]:
            print(f"{issue['severity']}\t{issue['code']}\t{issue['route']}\t{issue['message']}")
        print(f"Report: {result['report_paths']['markdown']}")
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())

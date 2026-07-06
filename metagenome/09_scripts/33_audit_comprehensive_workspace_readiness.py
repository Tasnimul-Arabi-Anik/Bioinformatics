#!/usr/bin/env python3
"""Roll up workspace audits into one comprehensive readiness report."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_consolidation"
DEFAULT_STORAGE_ROOT = Path("/mnt/storage/db")
FULL_REFRESH_LABELS = "40, 28, 36, 29, 30, 31, 34, 16, 07, 11, 37, 32, and 33"
RUN_MANIFEST_COMPLETED_STATUSES = {"pass", "pass_with_limitations", "fail", "blocked"}
RUN_MANIFEST_REQUIRED_GATE_COLUMNS = {
    "assertion_command",
    "assertion_output",
    "assertion_status",
    "reporting_gate",
}

AUDIT_SOURCES = [
    {
        "source_id": "future_agent_readiness",
        "title": "Future-agent readiness audit",
        "path": "08_reports/workspace_consolidation/future_agent_readiness_audit.json",
        "refresh_command": "python3 09_scripts/40_audit_future_agent_readiness.py --json",
    },
    {
        "source_id": "shared_databases",
        "title": "Shared database audit",
        "path": "08_reports/workspace_consolidation/shared_database_audit.json",
        "refresh_command": "python3 09_scripts/28_audit_shared_databases.py --json",
    },
    {
        "source_id": "external_phage_status",
        "title": "External phage storage status",
        "path": "08_reports/workspace_consolidation/external_phage_storage_asset_status_20260704.json",
        "refresh_command": "python3 09_scripts/37_write_external_phage_storage_status.py --json",
    },
    {
        "source_id": "work_cache",
        "title": "Work-cache reference audit",
        "path": "08_reports/workspace_consolidation/work_cache_reference_audit.json",
        "refresh_command": "python3 09_scripts/29_audit_work_cache_references.py --json",
    },
    {
        "source_id": "pipeline_tools",
        "title": "Pipeline/tool readiness audit",
        "path": "08_reports/workspace_consolidation/pipeline_tool_readiness_audit.json",
        "refresh_command": "python3 09_scripts/30_audit_pipeline_tool_readiness.py --json",
    },
    {
        "source_id": "database_cleanup_plan",
        "title": "Shared database symlink cleanup plan",
        "path": "08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.json",
        "refresh_command": "python3 09_scripts/31_plan_shared_database_symlink_cleanup.py --json",
    },
    {
        "source_id": "result_provenance",
        "title": "Result/provenance inventory",
        "path": "08_reports/workspace_consolidation/result_provenance_inventory.json",
        "refresh_command": "python3 09_scripts/32_audit_result_provenance_inventory.py --json",
    },
    {
        "source_id": "metadata_inventory",
        "title": "Metadata/samplesheet inventory",
        "path": "08_reports/workspace_consolidation/metadata_samplesheet_inventory.json",
        "refresh_command": "python3 09_scripts/34_audit_metadata_samplesheet_inventory.py --json",
    },
    {
        "source_id": "mag_candidates",
        "title": "MAG candidate registry audit",
        "path": "08_reports/mag_biological_validation/mag_candidate_registry_summary.json",
        "refresh_command": "python3 09_scripts/16_mag_candidate_audit.py --json",
    },
    {
        "source_id": "paper_reproduction",
        "title": "Paper reproduction audit",
        "path": "08_reports/paper_reproduction/paper_reproduction_screening.json",
        "refresh_command": "python3 09_scripts/07_paper_reproduction_audit.py --json",
    },
    {
        "source_id": "publication_registry",
        "title": "Publication reproduction registry audit",
        "path": "08_reports/publication_reproduction/publication_reproduction_registry_summary.json",
        "refresh_command": "python3 09_scripts/11_publication_reproduction_registry.py --json",
    },
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create a non-destructive reviewer-facing roll-up of database, tool, "
            "result, work-cache, MAG, reproduction, and real-project readiness evidence."
        )
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="Workspace root.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--storage-root", type=Path, default=DEFAULT_STORAGE_ROOT, help="Shared database storage root.")
    parser.add_argument("--workspace-cap-gb", type=float, default=500.0, help="Workspace soft cap in GB.")
    parser.add_argument(
        "--max-source-audit-age-minutes",
        type=float,
        default=1440.0,
        help="Warn when any component source audit is older than this many minutes.",
    )
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    parser.add_argument("--no-write", action="store_true", help="Run checks without writing report files.")
    return parser.parse_args()


def parse_timestamp(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def source_audit_freshness(records: list[dict[str, Any]], generated_at: datetime) -> dict[str, Any]:
    parsed = [parse_timestamp(str(row.get("timestamp_utc", ""))) for row in records if row.get("exists")]
    timestamps = [item for item in parsed if item is not None]
    if not timestamps:
        return {
            "oldest_source_audit_timestamp_utc": "",
            "newest_source_audit_timestamp_utc": "",
            "max_source_audit_age_minutes": None,
            "missing_source_audit_timestamp_count": len(parsed),
        }
    oldest = min(timestamps)
    newest = max(timestamps)
    max_age_minutes = round(max((generated_at - item).total_seconds() / 60 for item in timestamps), 1)
    return {
        "oldest_source_audit_timestamp_utc": oldest.isoformat(timespec="seconds"),
        "newest_source_audit_timestamp_utc": newest.isoformat(timespec="seconds"),
        "max_source_audit_age_minutes": max_age_minutes,
        "missing_source_audit_timestamp_count": len(parsed) - len(timestamps),
    }


def annotate_source_audit_records(records: list[dict[str, Any]], generated_at: datetime, stale_after_minutes: float) -> None:
    for row in records:
        parsed = parse_timestamp(str(row.get("timestamp_utc", "")))
        row["source_audit_stale_after_minutes"] = stale_after_minutes
        if not row.get("exists"):
            row["source_audit_age_minutes"] = ""
            row["source_audit_freshness"] = "MISSING_SOURCE"
        elif parsed is None:
            row["source_audit_age_minutes"] = ""
            row["source_audit_freshness"] = "MISSING_TIMESTAMP"
        else:
            age_minutes = round((generated_at - parsed).total_seconds() / 60, 1)
            row["source_audit_age_minutes"] = age_minutes
            row["source_audit_freshness"] = "STALE" if age_minutes > stale_after_minutes else "CURRENT"


def relpath(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def du_gb(path: Path) -> float | None:
    if not path.exists() and not path.is_symlink():
        return None
    try:
        result = subprocess.run(["du", "-s", "-B1", str(path)], check=True, text=True, capture_output=True)
        size = int(result.stdout.split()[0])
    except (OSError, subprocess.CalledProcessError, ValueError, IndexError):
        return None
    return round(size / (1024**3), 3)


def filesystem_gb(path: Path) -> dict[str, Any]:
    if not path.exists() and not path.is_symlink():
        return {"size_gb": None, "available_gb": None, "use_percent": ""}
    try:
        result = subprocess.run(["df", "-B1", "-P", str(path)], check=True, text=True, capture_output=True)
        fields = result.stdout.strip().splitlines()[-1].split()
        size = int(fields[1])
        available = int(fields[3])
        use_percent = fields[4]
    except (OSError, subprocess.CalledProcessError, ValueError, IndexError):
        return {"size_gb": None, "available_gb": None, "use_percent": ""}
    return {
        "size_gb": round(size / (1024**3), 3),
        "available_gb": round(available / (1024**3), 3),
        "use_percent": use_percent,
    }


def load_json(path: Path) -> tuple[dict[str, Any] | None, str]:
    if not path.exists():
        return None, f"missing JSON report: {path}"
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"cannot read JSON report {path}: {exc}"
    if not isinstance(payload, dict):
        return None, f"JSON report is not an object: {path}"
    return payload, ""


def numeric(value: Any, default: float = 0.0) -> float:
    if value in {None, ""}:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def intish(value: Any) -> int:
    return int(numeric(value, 0.0))


def count_values(rows: list[dict[str, Any]], field: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        value = str(row.get(field, ""))
        if not value:
            continue
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def unique_filesystem_path_stats(rows: list[dict[str, Any]], *, approval_stage: str | None = None) -> dict[str, Any]:
    sizes_by_path: dict[str, float] = {}
    for row in rows:
        if approval_stage is not None and row.get("approval_stage") != approval_stage:
            continue
        value = str(row.get("path", "")).strip()
        if not value or not value.startswith("/"):
            continue
        size = numeric(row.get("size_gb"), 0.0)
        sizes_by_path[value] = max(sizes_by_path.get(value, 0.0), size)
    return {
        "count": len(sizes_by_path),
        "size_gb": round(sum(sizes_by_path.values()), 3),
    }


def audit_source_records(root: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], list[dict[str, str]]]:
    records: list[dict[str, Any]] = []
    payloads: dict[str, dict[str, Any]] = {}
    issues: list[dict[str, str]] = []
    for source in AUDIT_SOURCES:
        path = root / str(source["path"])
        payload, error = load_json(path)
        if error:
            records.append(
                {
                    "source_id": source["source_id"],
                    "title": source["title"],
                    "path": str(source["path"]),
                    "exists": False,
                    "status": "MISSING",
                    "timestamp_utc": "",
                    "error_count": 1,
                    "warning_count": 0,
                    "cleanup_candidate_count": 0,
                    "refresh_command": source["refresh_command"],
                }
            )
            issues.append({"severity": "ERROR", "code": "missing_source_audit", "source": str(source["source_id"]), "message": error})
            continue
        payloads[str(source["source_id"])] = payload or {}
        summary = payload.get("summary", payload) if payload else {}
        status = str(summary.get("status", "UNKNOWN"))
        error_count = intish(summary.get("error_count", 0))
        warning_count = intish(summary.get("warning_count", 0))
        cleanup_count = intish(summary.get("cleanup_candidate_count", 0))
        records.append(
            {
                "source_id": source["source_id"],
                "title": source["title"],
                "path": str(source["path"]),
                "exists": True,
                "status": status,
                "timestamp_utc": str(summary.get("timestamp_utc", "")),
                "error_count": error_count,
                "warning_count": warning_count,
                "cleanup_candidate_count": cleanup_count,
                "refresh_command": source["refresh_command"],
            }
        )
        if status in {"FAIL", "MISSING", "UNKNOWN"} or error_count:
            issues.append(
                {
                    "severity": "ERROR",
                    "code": "source_audit_not_passing",
                    "source": str(source["source_id"]),
                    "message": f"{source['title']} status is {status} with {error_count} errors",
                }
            )
        elif status != "PASS" or warning_count:
            issues.append(
                {
                    "severity": "WARN",
                    "code": "source_audit_has_limitations",
                    "source": str(source["source_id"]),
                    "message": f"{source['title']} status is {status}; warnings={warning_count}; cleanup_candidates={cleanup_count}",
                }
            )
        elif cleanup_count:
            issues.append(
                {
                    "severity": "WARN",
                    "code": "source_audit_has_cleanup_candidates",
                    "source": str(source["source_id"]),
                    "message": (
                        f"{source['title']} status is PASS with {cleanup_count} cleanup candidates; "
                        "inventory only, explicit approval required before any action"
                    ),
                }
            )
    return records, payloads, issues


def route_records(payloads: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    routes = payloads.get("pipeline_tools", {}).get("routes", [])
    records: list[dict[str, Any]] = []
    for row in routes if isinstance(routes, list) else []:
        if not isinstance(row, dict):
            continue
        records.append(
            {
                "route": row.get("route", ""),
                "route_status": row.get("route_status", ""),
                "pinned_version": row.get("pinned_version", ""),
                "wrapper_ready": row.get("wrapper_ready", ""),
                "workflow_cached": row.get("workflow_cached", ""),
                "docker_route_image_count": row.get("docker_route_image_count", ""),
                "primary_validation_status": row.get("primary_validation_status", ""),
                "primary_validation_mode": row.get("primary_validation_mode", ""),
                "best_validation_status": row.get("best_validation_status", ""),
                "best_validation_version": row.get("best_validation_version", ""),
                "best_validation_mode": row.get("best_validation_mode", ""),
                "best_validation_resume_evidence": row.get("best_validation_resume_evidence", ""),
                "validation_basis": row.get("validation_basis", ""),
                "technical_caveat": row.get("technical_caveat", ""),
                "next_validation_action": row.get("next_validation_action", ""),
                "biological_report_count": row.get("biological_report_count", ""),
                "database_note": row.get("database_note", ""),
            }
        )
    return records


def database_records(payloads: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    rows = payloads.get("shared_databases", {}).get("manifest_records", [])
    records: list[dict[str, Any]] = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        status = str(row.get("status", ""))
        if "VERIFIED" in status and row.get("target_exists"):
            readiness = "VERIFIED_STORAGE"
        elif "PLANNED" in status:
            readiness = "PLANNED_NOT_INSTALLED"
        elif status.startswith("NOT_INSTALLED") or "DEFER" in status:
            readiness = "DEFERRED_UNTIL_PROJECT_NEED"
        else:
            readiness = "REVIEW"
        records.append(
            {
                "database_id": row.get("database_id", ""),
                "route": row.get("route", ""),
                "readiness": readiness,
                "status": status,
                "biological_reason": row.get("biological_reason", ""),
                "input_required": row.get("input_required", ""),
                "interpreted_output": row.get("interpreted_output", ""),
                "version_or_build": row.get("version_or_build", ""),
                "expected_disk_gb": row.get("expected_disk_gb", ""),
                "source_url": row.get("source_url", ""),
                "source_provenance_class": row.get("source_provenance_class", ""),
                "license_or_reuse": row.get("license_or_reuse", ""),
                "reuse_terms_class": row.get("reuse_terms_class", ""),
                "limitation": row.get("limitation", ""),
                "current_path": row.get("current_path", ""),
                "current_exists": row.get("current_exists", ""),
                "current_is_symlink": row.get("current_is_symlink", ""),
                "target_path": row.get("target_path", ""),
                "target_exists": row.get("target_exists", ""),
                "target_size_gb": row.get("target_size_gb", ""),
                "next_action": row.get("next_action", ""),
            }
        )
    return records


def reproduction_records(payloads: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    paper = payloads.get("paper_reproduction", {}).get("summary", {})
    publication = payloads.get("publication_registry", {}).get("summary", {})
    records: list[dict[str, Any]] = []
    if paper:
        records.append(
            {
                "evidence": "paper_reproduction_manifest",
                "status": paper.get("status", ""),
                "record_count": paper.get("candidate_count", 0),
                "completed_count": "",
                "runnable_count": "",
                "bounded_download_gb": paper.get("selected_download_gb", ""),
                "status_detail": ";".join(str(item) for item in paper.get("selected_statuses", [])),
                "code_screening_detail": "",
                "source": paper.get("manifest", ""),
                "report_dir": paper.get("report_dir", ""),
            }
        )
    if publication:
        records.append(
            {
                "evidence": "publication_reproduction_registry",
                "status": publication.get("status", ""),
                "record_count": publication.get("publication_records", 0),
                "completed_count": publication.get("completed_records", 0),
                "runnable_count": publication.get("runnable_records", 0),
                "bounded_download_gb": publication.get("runnable_download_gb", ""),
                "status_detail": json.dumps(publication.get("status_counts", {}), sort_keys=True),
                "code_screening_detail": json.dumps(publication.get("code_screening_counts", {}), sort_keys=True),
                "source": publication.get("registry", ""),
                "report_dir": publication.get("outdir", ""),
            }
        )
    return records


def cleanup_gate_records(payloads: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    shared = payloads.get("shared_databases", {}).get("summary", {})
    work = payloads.get("work_cache", {}).get("summary", {})
    pipeline = payloads.get("pipeline_tools", {}).get("summary", {})
    symlink = payloads.get("database_cleanup_plan", {}).get("summary", {})
    results = payloads.get("result_provenance", {}).get("summary", {})
    metadata = payloads.get("metadata_inventory", {}).get("summary", {})
    return [
        {
            "gate": "duplicate_workspace_databases",
            "candidate_count": shared.get("cleanup_candidate_count", 0),
            "size_or_scope": "see shared_database_cleanup_candidates.tsv",
            "approval_required": True,
            "next_action": "use the shared database symlink cleanup plan; do not execute without explicit user approval",
        },
        {
            "gate": "prepared_database_symlink_cleanup",
            "candidate_count": symlink.get("ready_count", 0),
            "size_or_scope": f"{symlink.get('ready_workspace_size_gb', 0)} GB ready",
            "approval_required": True,
            "next_action": "execute generated cleanup script only after explicit approval, then rerun the full non-destructive workspace state refresh",
        },
        {
            "gate": "work_cache_review",
            "candidate_count": work.get("cleanup_candidate_count", 0),
            "size_or_scope": (
                f"work cache {work.get('work_size_gb', 0)} GB; "
                f"durable refs {work.get('durable_reference_present_count', 0)}; "
                f"storage-promoted refs {work.get('promoted_storage_source_count', 0)}; "
                f"non-reusable refs {work.get('documented_non_reusable_source_count', 0)}"
            ),
            "approval_required": True,
            "next_action": "preserve durable references, note verified storage-promoted and documented non-reusable sources, and review resume needs before cache cleanup",
        },
        {
            "gate": "docker_review",
            "candidate_count": pipeline.get("cleanup_candidate_count", 0),
            "size_or_scope": f"{pipeline.get('cleanup_candidate_unique_image_count', 0)} unique image IDs",
            "approval_required": True,
            "next_action": "review unrelated-project images; do not run global docker prune",
        },
        {
            "gate": "result_root_review",
            "candidate_count": results.get("cleanup_candidate_count", 0),
            "size_or_scope": (
                f"{results.get('cleanup_candidate_size_gb', 0)} GB cleanup candidates; "
                f"{results.get('result_size_gb', 0)} GB inventoried under 07_results"
            ),
            "approval_required": True,
            "next_action": "review report and command provenance before moving or deleting results",
        },
        {
            "gate": "metadata_samplesheet_review",
            "candidate_count": metadata.get("cleanup_candidate_count", 0),
            "size_or_scope": f"{metadata.get('project_count', 0)} metadata contexts and {metadata.get('samplesheet_count', 0)} samplesheets inventoried",
            "approval_required": True,
            "next_action": "review metadata, raw roots, samplesheets, and readiness reports before removing demo/example scaffolding",
        },
    ]


def project_readiness_records(root: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    projects = {path.parent.name for path in sorted((root / "08_reports" / "project_readiness").glob("*/readiness_summary.json"))}
    projects.update(path.parent.name for path in sorted((root / "08_reports" / "project_blueprints").glob("*/blueprint_audit.json")))
    for project in sorted(projects):
        path = root / "08_reports" / "project_readiness" / project / "readiness_summary.json"
        payload, error = load_json(path)
        blueprint_path = root / "08_reports" / "project_blueprints" / project / "blueprint_audit.json"
        blueprint_payload, blueprint_error = load_json(blueprint_path)
        project_class = "demo_or_example" if project.startswith("_") or project == "project_a" else "real_project"
        blueprint_status = "" if blueprint_error or not blueprint_payload else blueprint_payload.get("status", "")
        blueprint_issue_count = (
            len(blueprint_payload.get("issues", []))
            if isinstance(blueprint_payload, dict) and isinstance(blueprint_payload.get("issues", []), list)
            else ""
        )
        methods_rows = blueprint_payload.get("methods_checklist_rows", "") if isinstance(blueprint_payload, dict) else ""
        methods_open_gates = (
            blueprint_payload.get("methods_checklist_open_gate_count", "") if isinstance(blueprint_payload, dict) else ""
        )
        methods_status_counts = (
            json.dumps(blueprint_payload.get("methods_checklist_status_counts", {}), sort_keys=True)
            if isinstance(blueprint_payload, dict) and isinstance(blueprint_payload.get("methods_checklist_status_counts", {}), dict)
            else ""
        )
        run_manifest_summary = audit_project_run_manifest(root, project)
        if error or not payload:
            records.append(
                {
                    "project": project,
                    "project_class": project_class,
                    "blueprint_status": blueprint_status,
                    "blueprint_issue_count": blueprint_issue_count,
                    "methods_checklist_rows": methods_rows,
                    "methods_checklist_open_gate_count": methods_open_gates,
                    "methods_checklist_status_counts": methods_status_counts,
                    **run_manifest_summary,
                    "status": "UNREADABLE" if path.exists() else "",
                    "row_count": "",
                    "eligible_routes": "",
                    "issue_count": 1 if path.exists() else "",
                    "blueprint_report": relpath(blueprint_path, root) if blueprint_payload else "",
                    "report": relpath(path, root) if path.exists() else "",
                }
            )
            continue
        routes = payload.get("routes", [])
        eligible = []
        if isinstance(routes, list):
            for row in routes:
                if isinstance(row, dict) and intish(row.get("eligible_rows", 0)) > 0:
                    eligible.append(f"{row.get('route')}:{row.get('eligible_rows')}")
        records.append(
            {
                "project": project,
                "project_class": project_class,
                "blueprint_status": blueprint_status,
                "blueprint_issue_count": blueprint_issue_count,
                "methods_checklist_rows": methods_rows,
                "methods_checklist_open_gate_count": methods_open_gates,
                "methods_checklist_status_counts": methods_status_counts,
                **run_manifest_summary,
                "status": payload.get("status", ""),
                "row_count": payload.get("row_count", ""),
                "eligible_routes": ";".join(eligible),
                "issue_count": len(payload.get("issues", [])) if isinstance(payload.get("issues", []), list) else "",
                "blueprint_report": relpath(blueprint_path, root) if blueprint_payload else "",
                "report": relpath(path, root),
            }
        )
    return records


def audit_project_run_manifest(root: Path, project: str) -> dict[str, Any]:
    path = root / "06_runs" / project / "project_run_manifest.tsv"
    if not path.exists():
        return {
            "run_manifest_rows": "",
            "run_manifest_assertion_status_counts": "",
            "run_manifest_assertion_pending_count": "",
            "run_manifest_completed_pending_assertion_count": "",
            "run_manifest_completed_assertion_output_missing_count": "",
            "run_manifest_reporting_gate_missing_count": "",
            "run_manifest_assertion_command_missing_count": "",
            "run_manifest_missing_gate_column_count": "",
            "run_manifest_report": "",
        }
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fieldnames = set(reader.fieldnames or [])
        rows = [dict(row) for row in reader]
    missing_gate_columns = sorted(RUN_MANIFEST_REQUIRED_GATE_COLUMNS - fieldnames)
    assertion_status_counts: dict[str, int] = {}
    assertion_pending_count = 0
    completed_pending_assertion_count = 0
    completed_assertion_output_missing_count = 0
    reporting_gate_missing_count = 0
    assertion_command_missing_count = 0
    for row in rows:
        assertion_status = str(row.get("assertion_status", "")).strip().lower()
        assertion_status_counts[assertion_status or "blank"] = assertion_status_counts.get(assertion_status or "blank", 0) + 1
        run_status = str(row.get("status", "")).strip().lower()
        completed = run_status in RUN_MANIFEST_COMPLETED_STATUSES
        if assertion_status == "pending":
            assertion_pending_count += 1
        if completed and assertion_status in {"", "pending"}:
            completed_pending_assertion_count += 1
        reporting_gate = str(row.get("reporting_gate", "")).strip()
        if not reporting_gate:
            reporting_gate_missing_count += 1
        assertion_command = str(row.get("assertion_command", "")).strip().replace("<project>", project)
        if not assertion_command:
            assertion_command_missing_count += 1
        elif not (root / assertion_command).exists():
            assertion_command_missing_count += 1
        assertion_output = str(row.get("assertion_output", "")).strip().replace("<project>", project)
        if completed and assertion_status in {"pass", "pass_with_limitations"}:
            if not assertion_output:
                completed_assertion_output_missing_count += 1
            else:
                assertion_path = root / assertion_output
                if not assertion_path.exists():
                    completed_assertion_output_missing_count += 1
    return {
        "run_manifest_rows": len(rows),
        "run_manifest_assertion_status_counts": json.dumps(dict(sorted(assertion_status_counts.items())), sort_keys=True),
        "run_manifest_assertion_pending_count": assertion_pending_count,
        "run_manifest_completed_pending_assertion_count": completed_pending_assertion_count,
        "run_manifest_completed_assertion_output_missing_count": completed_assertion_output_missing_count,
        "run_manifest_reporting_gate_missing_count": reporting_gate_missing_count,
        "run_manifest_assertion_command_missing_count": assertion_command_missing_count,
        "run_manifest_missing_gate_column_count": len(missing_gate_columns),
        "run_manifest_report": relpath(path, root),
    }


def next_action_records(payloads: dict[str, dict[str, Any]], project_records: list[dict[str, Any]]) -> list[dict[str, str]]:
    symlink_summary = payloads.get("database_cleanup_plan", {}).get("summary", {})
    symlink_ready_count = intish(symlink_summary.get("ready_count", 0)) if isinstance(symlink_summary, dict) else 0
    gated_real_projects = [
        row
        for row in project_records
        if row["project_class"] == "real_project"
        and (row.get("blueprint_status") != "PASS" or row.get("status") != "PASS")
        or (
            row["project_class"] == "real_project"
            and (
                intish(row.get("run_manifest_completed_pending_assertion_count", 0)) > 0
                or intish(row.get("run_manifest_completed_assertion_output_missing_count", 0)) > 0
                or intish(row.get("run_manifest_reporting_gate_missing_count", 0)) > 0
                or intish(row.get("run_manifest_assertion_command_missing_count", 0)) > 0
                or intish(row.get("run_manifest_missing_gate_column_count", 0)) > 0
            )
        )
    ]
    real_project_gate_action = "No remaining real-project blueprint/readiness WARN/FAIL gates are currently present."
    if gated_real_projects:
        real_project_gate_action = (
            "Complete remaining real-project blueprint/readiness/assertion/reporting gates before biological interpretation: "
            + "; ".join(
                f"{row['project']} blueprint={row.get('blueprint_status') or 'missing'} "
                f"readiness={row.get('status') or 'missing'} "
                f"completed_assertion_pending={row.get('run_manifest_completed_pending_assertion_count', '')} "
                f"assertion_output_missing={row.get('run_manifest_completed_assertion_output_missing_count', '')} "
                f"reporting_gate_missing={row.get('run_manifest_reporting_gate_missing_count', '')}"
                for row in gated_real_projects
            )
        )
    actions = [
        {
            "priority": "1",
            "area": "state_refresh",
            "action": f"Run audits {FULL_REFRESH_LABELS} before cleanup, tool install, database download, run launch, or route-readiness claims.",
        },
        {
            "priority": "3",
            "area": "real_project_gate",
            "action": real_project_gate_action,
        },
        {
            "priority": "4",
            "area": "real_project",
            "action": "For the next real dataset, create or audit a project blueprint, complete WARN gates, and start with a small taxprofiler or marker-appropriate pilot before MAG or funcscan.",
        },
        {
            "priority": "5",
            "area": "databases",
            "action": (
                "Do not download, update, or select large resources by default. GTDB-Tk R232, CheckM2 v1.1.0, broad BUSCO ODB12 lineages, "
                "and MetaPhlAn Jan 2025 are already staged, but still require project-specific selection before interpretation; CAT, CARD/RGI, "
                "DeepARG, antiSMASH, HUMAnN, larger Kraken2/Bracken, and other unstaged resources need a project blueprint or validation plan "
                "with biological question, input type, interpreted output, source URL, expected disk use, license/reuse terms, and known limitation."
            ),
        },
        {
            "priority": "6",
            "area": "route_limitations",
            "action": "Keep route claims at PASS_WITH_LIMITATIONS while primary validation pins rely on compatibility evidence.",
        },
        {
            "priority": "7",
            "area": "reporting",
            "action": "Before manuscript-style or publication-ready claims, use docs/manuscript_reporting_checklist.md to verify metadata, commands, workflow versions, databases, QC, and limitations.",
        },
    ]
    if symlink_ready_count > 0:
        actions.insert(
            1,
            {
                "priority": "2",
                "area": "database_cleanup",
                "action": "If the user explicitly approves cleanup, run the generated shared database symlink cleanup execute script and then run bash 09_scripts/35_refresh_workspace_state.sh.",
            },
        )
    real_projects = [row for row in project_records if row["project_class"] == "real_project"]
    if real_projects and not gated_real_projects:
        actions.insert(
            2 if symlink_ready_count > 0 else 1,
            {
                "priority": "2",
                "area": "operator_decision",
                "action": (
                    "Current real-project gates are clean. If no new real inputs, validation claim, or reproduction target is active, "
                    "stop after refresh; the next useful work is a project blueprint, documented validation/reproduction plan, or bounded "
                    "pilot from existing command stubs, not broad database/tool installation."
                ),
            },
        )
    if not real_projects:
        actions.insert(
            2,
            {
                "priority": "2",
                "area": "real_project",
                "action": "No active real project readiness record is present; create a project blueprint before running analyses.",
            },
        )
    mag_summary = payloads.get("mag_candidates", {}).get("summary", {})
    if mag_summary.get("next_candidates"):
        actions.append(
            {
                "priority": "6",
                "area": "mag_validation",
                "action": "Screen the next MAG candidates listed by the MAG registry before any additional MAG downloads.",
            }
        )
    return actions


def write_tsv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("")
        return
    fields = list(rows[0].keys())
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_tsv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def sum_size(rows: list[dict[str, str]]) -> float:
    return round(sum(numeric(row.get("size_gb"), 0.0) for row in rows), 3)


def cleanup_candidate_records(outdir: Path) -> list[dict[str, Any]]:
    specs = [
        {
            "source": "shared_databases",
            "file": "shared_database_cleanup_candidates.tsv",
            "path_field": "path",
            "size_field": "size_gb",
            "action_field": "recommended_action",
            "approval_field": "requires_approval",
            "type_field": "candidate_type",
            "stage_field": "",
            "default_type": "duplicate_database",
            "default_stage": "REVIEW_REQUIRED",
        },
        {
            "source": "database_symlink_plan",
            "file": "shared_database_symlink_cleanup_plan.tsv",
            "path_field": "current_path",
            "size_field": "workspace_size_gb",
            "action_field": "planned_action",
            "approval_field": "approval_required",
            "type_field": "",
            "stage_field": "status",
            "default_type": "prepared_database_symlink_cleanup",
            "default_stage": "EXPLICIT_APPROVAL_REQUIRED",
        },
        {
            "source": "work_cache",
            "file": "work_cache_reference_audit_cleanup_candidates.tsv",
            "path_field": "path",
            "size_field": "size_gb",
            "action_field": "recommended_action",
            "approval_field": "requires_approval",
            "type_field": "candidate_type",
            "stage_field": "",
            "default_type": "work_cache_review",
            "default_stage": "REVIEW_REQUIRED",
        },
        {
            "source": "pipeline_tools",
            "file": "pipeline_tool_readiness_cleanup_candidates.tsv",
            "path_field": "path",
            "size_field": "size",
            "action_field": "recommended_action",
            "approval_field": "requires_approval",
            "type_field": "candidate_type",
            "stage_field": "",
            "default_type": "docker_review",
            "default_stage": "OWNER_REVIEW_REQUIRED",
        },
        {
            "source": "result_provenance",
            "file": "result_provenance_inventory_cleanup_candidates.tsv",
            "path_field": "path",
            "size_field": "size_gb",
            "action_field": "recommended_action",
            "approval_field": "requires_approval",
            "type_field": "candidate_type",
            "stage_field": "",
            "default_type": "result_root_review",
            "default_stage": "REVIEW_REQUIRED",
        },
        {
            "source": "metadata_inventory",
            "file": "metadata_samplesheet_inventory_cleanup_candidates.tsv",
            "path_field": "path",
            "size_field": "size_gb",
            "action_field": "recommended_action",
            "approval_field": "requires_approval",
            "type_field": "candidate_type",
            "stage_field": "",
            "default_type": "metadata_samplesheet_review",
            "default_stage": "REVIEW_REQUIRED",
        },
    ]
    records: list[dict[str, Any]] = []
    for spec in specs:
        rows = read_tsv_rows(outdir / str(spec["file"]))
        for row in rows:
            size_field = str(spec["size_field"])
            size_text = str(row.get(size_field, ""))
            size_gb = ""
            if size_field in {"size_gb", "workspace_size_gb"}:
                size_gb = size_text
            type_field = str(spec["type_field"])
            stage_field = str(spec["stage_field"])
            records.append(
                {
                    "source": spec["source"],
                    "source_file": spec["file"],
                    "candidate_id": row.get("candidate_id", ""),
                    "candidate_type": row.get(type_field, spec["default_type"]) if type_field else spec["default_type"],
                    "path": row.get(str(spec["path_field"]), ""),
                    "size_gb": size_gb,
                    "size_text": size_text,
                    "approval_stage": row.get(stage_field, spec["default_stage"]) if stage_field else spec["default_stage"],
                    "requires_approval": row.get(str(spec["approval_field"]), ""),
                    "recommended_action": row.get(str(spec["action_field"]), ""),
                    "risk": row.get("risk", ""),
                }
            )
    return records


def write_cleanup_packet(path: Path, result: dict[str, Any], root: Path) -> None:
    summary = result["summary"]
    outdir = path.parent
    shared_candidates = read_tsv_rows(outdir / "shared_database_cleanup_candidates.tsv")
    work_candidates = read_tsv_rows(outdir / "work_cache_reference_audit_cleanup_candidates.tsv")
    result_candidates = read_tsv_rows(outdir / "result_provenance_inventory_cleanup_candidates.tsv")
    metadata_candidates = read_tsv_rows(outdir / "metadata_samplesheet_inventory_cleanup_candidates.tsv")
    database_records_by_id = {
        str(row.get("database_id", "")): row
        for row in result.get("databases", [])
        if isinstance(row, dict)
    }

    cleanup_gates = {row["gate"]: row for row in result["cleanup_gates"]}
    database_gate = cleanup_gates.get("prepared_database_symlink_cleanup", {})
    work_gate = cleanup_gates.get("work_cache_review", {})
    docker_gate = cleanup_gates.get("docker_review", {})
    result_gate = cleanup_gates.get("result_root_review", {})
    metadata_gate = cleanup_gates.get("metadata_samplesheet_review", {})
    database_ready_count = intish(database_gate.get("candidate_count", 0))
    database_ready_size = str(database_gate.get("size_or_scope", "0 GB ready"))
    if database_ready_count > 0:
        approval_ready_position = (
            "Only one cleanup class is currently approval-ready: replacing duplicate workspace "
            "database directories with symlinks to verified `/mnt/storage/db` copies. Every other "
            "class is review-only."
        )
        database_boundary_allowed = (
            "Run only `shared_database_symlink_cleanup_execute.sh` with "
            "`METAGENOME_APPROVED_DB_SYMLINK_CLEANUP=yes`, then rerun "
            "`bash 09_scripts/35_refresh_workspace_state.sh`."
        )
        database_priority_decision = (
            "Optional approval-ready action if the user wants SSD space back. Use only the "
            "generated execute script and rerun the full state refresh."
        )
    else:
        approval_ready_position = (
            "No cleanup class is currently approval-ready. The duplicate-database symlink plan "
            "has zero selected rows; all listed work-cache, Docker, result, metadata, and "
            "shared-database records are review-only evidence until a refreshed plan says otherwise."
        )
        database_boundary_allowed = (
            "No action is currently allowed because the refreshed symlink cleanup plan has zero "
            "selected rows. Do not run the execute script unless a future refreshed plan reports "
            "approval-ready candidates and the user explicitly approves them."
        )
        database_priority_decision = (
            "No approval-ready database cleanup remains. Preserve current symlinks and rerun the "
            "refresh bundle before considering any future database cleanup."
        )

    lines = [
        "# Cleanup Review Packet",
        "",
        "Status: `REVIEW_ONLY_DO_NOT_EXECUTE`",
        "",
        f"Prepared from workspace consolidation audits refreshed through `{summary['timestamp_utc']}`.",
        "",
        "## Reviewer Position",
        "",
        "The workspace is not blocked by disk pressure right now. The practical stance is to keep validated outputs, keep route caches unless a specific cleanup is approved, and avoid turning cleanup into a side project.",
        "",
        f"- Workspace usage: `{summary['workspace_gb']}` GB of `{summary['workspace_cap_gb']}` GB.",
        f"- Workspace filesystem free: `{summary['workspace_filesystem_available_gb']}` GB of `{summary['workspace_filesystem_size_gb']}` GB (`{summary['workspace_filesystem_use_percent']}` used).",
        f"- Shared database root: `{summary['storage_gb']}` GB at `{summary['storage_root']}`.",
        f"- Shared database filesystem free: `{summary['storage_filesystem_available_gb']}` GB of `{summary['storage_filesystem_size_gb']}` GB (`{summary['storage_filesystem_use_percent']}` used).",
        f"- Current rollup status: `{summary['status']}` with `{summary['error_count']}` errors and `{summary['warning_count']}` warnings.",
        f"- Approval-gated cleanup candidates in the rollup: `{summary['approval_cleanup_candidate_count']}`.",
        f"- De-duplicated cleanup filesystem paths: `{summary['cleanup_candidate_unique_filesystem_path_count']}` paths / `{summary['cleanup_candidate_unique_filesystem_path_size_gb']}` GB.",
        f"- Approval-ready de-duplicated filesystem paths: `{summary['cleanup_candidate_approval_ready_unique_filesystem_path_count']}` paths / `{summary['cleanup_candidate_approval_ready_unique_filesystem_path_size_gb']}` GB.",
        "",
        "Reviewer-facing cleanup packets and comprehensive roll-up outputs are intentionally excluded from `09_scripts/29_audit_work_cache_references.py` durable-reference scanning. Paths listed there are review evidence only and do not protect or preserve a work-cache file merely because a generated summary mentions them.",
        "",
        "De-duplicated path metrics use absolute filesystem paths and keep the largest numeric size when multiple source audits describe the same path. They exclude Docker tags and other non-path identifiers. Source subtotal counts remain useful for provenance, but they are not additive physical disk estimates.",
        "",
        approval_ready_position,
        "",
        "## Approval Boundary",
        "",
        "| Boundary | Applies to | What is allowed | What remains blocked |",
        "| --- | --- | --- | --- |",
        "| No approval required | Current report review and audit refresh commands | Reading reports and rerunning non-destructive audits. | Moving, deleting, pruning, downloading large databases, or launching workflows. |",
        f"| Explicit database-cleanup approval required | `{database_ready_count}` duplicate workspace database candidates; {database_ready_size} | {database_boundary_allowed} | Any cleanup outside a refreshed generated database symlink script. |",
        f"| Separate path-level approval required | `{work_gate.get('candidate_count', 0)}` work-cache review candidates and `{result_gate.get('candidate_count', 0)}` result-root review candidates | Only after reviewing provenance, resume value, and exact paths with the user. | Bulk work-cache deletion, result deletion, or cache pruning. |",
        f"| Separate owner review required | `{docker_gate.get('candidate_count', 0)}` Docker tag review candidates and `{metadata_gate.get('candidate_count', 0)}` metadata/sample review candidates | Only after confirming project ownership and value. | Global Docker prune, broad image removal, or deleting example metadata by default. |",
        "",
        "## Cleanup Priority",
        "",
        "| Priority | Class | Current evidence | Practical decision |",
        "| --- | --- | --- | --- |",
        f"| 1 | Duplicate workspace database copies | `{database_ready_count}` ready candidates; `{database_ready_size}` | {database_priority_decision} |",
        f"| 2 | Work cache large files | `{work_gate.get('candidate_count', 0)}` review candidates totaling `{sum_size(work_candidates)}` GB by listed file sizes; {work_gate.get('size_or_scope', 'work cache not inventoried')} | High possible space impact, but not approval-ready. Preserve durable refs, note verified storage-promoted and documented non-reusable sources, and review resume/provenance/scoring needs before any targeted deletion. |",
        f"| 3 | Docker image review | `{docker_gate.get('candidate_count', 0)}` tags / {docker_gate.get('size_or_scope', 'unknown unique image IDs')} | Review-only. Many tags may be unrelated to this workspace; do not run global Docker prune. |",
        f"| 4 | Result roots | `{result_gate.get('candidate_count', 0)}` review candidates; {result_gate.get('size_or_scope', 'result size not inventoried')} | Low value to clean. Keep unless the user explicitly wants example scaffolding removed. |",
        f"| 5 | Metadata/sample contexts | `{metadata_gate.get('candidate_count', 0)}` review candidates; {metadata_gate.get('size_or_scope', 'metadata scope not inventoried')} | Low value to clean. Keep unless the user explicitly wants example scaffolding removed. |",
        "",
        "## Database Symlink Cleanup State",
        "",
    ]
    if database_ready_count > 0:
        lines.extend(
            [
                "This action is optional. It moves duplicate workspace database copies into a storage backup directory and creates symlinks at the original workspace paths, preserving command compatibility while freeing SSD copy space.",
                "",
                "Run only after explicit user approval:",
                "",
                "```bash",
                "METAGENOME_APPROVED_DB_SYMLINK_CLEANUP=yes bash 06_runs/_workspace_consolidation/database_cleanup/shared_database_symlink_cleanup_execute.sh",
                "bash 09_scripts/35_refresh_workspace_state.sh",
                "```",
                "",
                "Approval-ready database candidates:",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "The refreshed `shared_database_symlink_cleanup_plan` has no selected candidate rows, so there is no approval-ready database cleanup action to execute.",
                "",
                "Do not run `shared_database_symlink_cleanup_execute.sh` from this packet. If a future refresh reports nonzero ready candidates, review the regenerated plan and ask for explicit approval before running it.",
                "",
                "Review-only shared-database records:",
                "",
            ]
        )
    if shared_candidates:
        for row in shared_candidates:
            candidate_id = row.get("candidate_id", "")
            database_id = candidate_id.split(":", 1)[0]
            database = database_records_by_id.get(database_id, {})
            source_class = database.get("source_provenance_class") or "UNKNOWN"
            reuse_class = database.get("reuse_terms_class") or "UNKNOWN"
            target_path = database.get("target_path") or ""
            lines.append(
                f"- `{row.get('candidate_type', '')}` `{candidate_id}`: `{row.get('path', '')}` "
                f"(`{row.get('size_gb', '')}` GB). Approval stage: `{row.get('approval_stage', 'REVIEW_REQUIRED')}`; approval required: `{row.get('requires_approval', '')}`. "
                f"Source class: `{source_class}`; reuse class: `{reuse_class}`; storage target: `{target_path}`."
            )
    else:
        lines.append("- No shared-database cleanup records are currently listed.")

    lines.extend([
        "",
        "## Work Cache Review",
        "",
        "The work cache has the largest possible space impact, but it is deliberately not approval-ready. These files may be needed for Nextflow resume, validation scoring, or reproducing MAG validation details.",
        "",
        "Top work-cache review candidates:",
        "",
        "| Size GB | Path | Review reason |",
        "| ---: | --- | --- |",
    ])
    if work_candidates:
        for row in sorted(work_candidates, key=lambda item: numeric(item.get("size_gb"), 0.0), reverse=True)[:10]:
            lines.append(f"| `{row.get('size_gb', '')}` | `{row.get('path', '')}` | {row.get('risk', '')} |")
    else:
        lines.append("| `0` | none listed | no work-cache cleanup candidates are currently listed |")

    lines.extend([
        "",
        "Before any work-cache cleanup, inspect `08_reports/workspace_consolidation/work_cache_reference_audit.md`, confirm related result outputs and run commands are durable, distinguish `DURABLE_REFERENCE_PRESENT`, `PROMOTED_STORAGE_SOURCE_PRESENT`, and `DOCUMENTED_NON_REUSABLE_WORK_SOURCE`, decide whether resume is still valuable, then ask for explicit path-level approval.",
        "",
        "## Docker Review",
        "",
        "Docker cleanup is not a metagenome-workspace action yet. Docker tag sizes are not additive because tags can share layers and image IDs. Do not use `docker system prune`, `docker image prune`, or bulk `docker rmi` for this goal without a separate owner review and explicit approval.",
        "",
        "## Low-Value Demo Cleanup",
        "",
        "These candidates are zero-size review items. They are not worth spending time on unless the user asks for a cleaner tree.",
        "",
        "Result roots:",
    ])
    if result_candidates:
        for row in result_candidates:
            lines.append(f"- `{row.get('path', '')}` (`{row.get('candidate_type', '')}`, `{row.get('size_gb', '')}` GB).")
    else:
        lines.append("- No result-root cleanup candidates are currently listed.")
    lines.extend(["", "Metadata/sample contexts:"])
    if metadata_candidates:
        for row in metadata_candidates:
            lines.append(f"- `{row.get('path', '')}` (`{row.get('candidate_type', '')}`, `{row.get('size_gb', '')}` GB).")
    else:
        lines.append("- No metadata/sample cleanup candidates are currently listed.")

    lines.extend([
        "",
        "## Keep By Default",
        "",
        "Do not treat the following as cleanup targets by default:",
        "",
        "- MAG validation results and reports under `07_results/_mag_biological_validation/` and `08_reports/mag_biological_validation/`.",
        "- Publication, paper-reproduction, mock-validation, and technical-validation outputs that support route claims.",
        "- `06_runs/` command provenance and wrapper logs.",
        "- Real project data, BMC run outputs, BMC metadata, and BMC samplesheets.",
        "- Database manifests, database sheets, storage verification reports, and `/mnt/storage/db` assets.",
        "- Any Docker image tied to current nf-core validation or another active workspace.",
        "",
        "## Current Non-Cleanup Next Steps",
        "",
        "- Keep route status at `PASS_WITH_LIMITATIONS` until primary pins and project-specific databases are stronger.",
        "- Keep using the workspace-local `nf-core` CLI and ShellCheck environments for inspection and static checks; they are documented in `docs/future_agent_runbook.md` and the pipeline/tool audit.",
        "- For BMC, Greengenes2 2024.09 DADA2 taxonomy is now staged, checksum-verified, and used by completed `run_003_greengenes2_taxonomy`; report it as modern ASV taxonomy only, not strict manuscript-comparable legacy Greengenes OTU reproduction.",
        "- Do not add, update, or select GTDB-Tk, CheckM/CheckM2, BUSCO, CAT, HUMAnN, CARD/RGI, DeepARG, antiSMASH, or other large resources until a project blueprint or validation plan records the biological need, interpreted output, source, size, terms, and limitations. Already-staged databases still require project-specific selection before interpretation.",
        "",
        "## Source Files",
        "",
        "- `08_reports/workspace_consolidation/comprehensive_workspace_readiness.md`",
        "- `08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.md`",
        "- `08_reports/workspace_consolidation/work_cache_reference_audit.md`",
        "- `08_reports/workspace_consolidation/pipeline_tool_readiness_audit.md`",
        "- `08_reports/workspace_consolidation/result_provenance_inventory.md`",
        "- `08_reports/workspace_consolidation/metadata_samplesheet_inventory.md`",
        "- `docs/cleanup_approval_guide.md`",
    ])
    path.write_text("\n".join(lines) + "\n")



def write_markdown(path: Path, result: dict[str, Any]) -> None:
    summary = result["summary"]
    reporting_state = "REVIEW_GATE_PRESENT" if summary.get("manuscript_reporting_checklist_present") else "MISSING_REVIEW_GATE"
    lines = [
        "# Comprehensive Workspace Readiness",
        "",
        f"Status: `{summary['status']}`",
        "",
        f"Generated: `{summary['timestamp_utc']}`",
        "",
        "## Bottom Line",
        "",
        "The workspace is ready for bounded, documented metagenomics pilots through nf-core wrappers, with important limitations. It is not a complete offline installation for every metagenomic question, and cleanup remains approval-gated.",
        "",
        "## Summary",
        "",
        f"- Workspace usage: `{summary['workspace_gb']}` GB of `{summary['workspace_cap_gb']}` GB",
        f"- Workspace filesystem free: `{summary['workspace_filesystem_available_gb']}` GB of `{summary['workspace_filesystem_size_gb']}` GB (`{summary['workspace_filesystem_use_percent']}` used)",
        f"- Shared database storage usage: `{summary['storage_gb']}` GB at `{summary['storage_root']}`",
        f"- Shared database filesystem free: `{summary['storage_filesystem_available_gb']}` GB of `{summary['storage_filesystem_size_gb']}` GB (`{summary['storage_filesystem_use_percent']}` used)",
        f"- Source audits: `{summary['source_audit_count']}`",
        f"- Installation posture: `{summary['installation_posture']}`",
        f"- Large database install gate: `{summary['large_database_install_gate']}`",
        f"- Default database policy: `{summary['default_database_policy']}`",
        f"- Manuscript/reporting checklist: `{summary['manuscript_reporting_checklist_state']}` at `{summary['manuscript_reporting_checklist_path']}`",
        f"- Manuscript/reporting gate: `{summary['manuscript_reporting_gate']}`",
        f"- Oldest source audit timestamp: `{summary['oldest_source_audit_timestamp_utc']}`",
        f"- Newest source audit timestamp: `{summary['newest_source_audit_timestamp_utc']}`",
        f"- Maximum source audit age at roll-up: `{summary['max_source_audit_age_minutes']}` minutes",
        f"- Source audit stale warning threshold: `{summary['source_audit_stale_after_minutes']}` minutes",
        f"- Future-agent readiness: `{summary['future_agent_readiness_status']}` with `{summary['future_agent_matrix_row_count']}` matrix rows, `{summary['future_agent_ready_or_gated_row_count']}` ready/gated rows, `{summary['future_agent_error_count']}` errors, and `{summary['future_agent_warning_count']}` warnings",
        f"- Routes usable with limitations: `{summary['routes_with_limitations']}` of `{summary['route_count']}`",
        f"- Verified storage databases: `{summary['verified_storage_database_count']}`",
        f"- Unregistered storage assets: `{summary['unregistered_storage_asset_count']}` / `{summary['unregistered_storage_asset_size_gb']}` GB",
        f"- Recently modified unregistered storage assets: `{summary['unregistered_storage_recent_asset_count']}` within `{summary['unregistered_storage_recent_threshold_minutes']}` minutes; names `{summary['unregistered_storage_recent_asset_names']}`",
        f"- Active storage-referencing processes: `{summary['shared_storage_active_process_count']}` total; `{summary['unregistered_storage_active_process_asset_count']}` unregistered assets affected; names `{summary['unregistered_storage_active_process_asset_names']}`",
        f"- Unregistered storage review queue: `{summary['unregistered_storage_review_record_count']}` records; `{summary['unregistered_storage_review_open_gate_count']}` open gates; `{summary['unregistered_storage_review_missing_record_count']}` missing review records",
        f"- Planned not-installed concrete database assets: `{summary['planned_database_count']}`",
        f"- Deferred database decisions: `{summary['deferred_database_count']}`",
        f"- Deferred source-candidate records: `{summary['deferred_source_candidate_count']}`",
        f"- Database source provenance classes: `{summary['database_source_provenance_class_counts']}`",
        f"- Database reuse/terms classes: `{summary['database_reuse_terms_class_counts']}`",
        f"- Paper reproduction candidates: `{summary['paper_reproduction_candidate_count']}`; selected download `{summary['paper_reproduction_selected_download_gb']}` GB",
        f"- Publication reproduction records: `{summary['publication_reproduction_record_count']}` total; `{summary['publication_reproduction_completed_count']}` completed; `{summary['publication_reproduction_runnable_count']}` runnable",
        f"- Publication runnable download: `{summary['publication_reproduction_runnable_download_gb']}` GB",
        f"- Publication status counts: `{summary['publication_reproduction_status_counts']}`",
        f"- Publication code-screening counts: `{summary['publication_reproduction_code_screening_counts']}`",
        f"- Real project readiness records: `{summary['real_project_count']}`",
        f"- Real project blueprint PASS records: `{summary['real_project_blueprint_pass_count']}` of `{summary['real_project_count']}`",
        f"- Real project methods checklist ready records: `{summary['real_project_methods_checklist_ready_count']}` of `{summary['real_project_count']}`",
        f"- Real project methods checklist open gates: `{summary['real_project_methods_checklist_open_gate_count']}`",
        f"- Real project methods checklist missing audits: `{summary['real_project_methods_checklist_missing_count']}`",
        f"- Real project run-manifest rows: `{summary['real_project_run_manifest_rows']}`",
        f"- Real project pending assertion rows: `{summary['real_project_run_manifest_pending_assertion_count']}`",
        f"- Real project completed runs with pending assertions: `{summary['real_project_run_manifest_completed_pending_assertion_count']}`",
        f"- Real project completed asserted runs with missing assertion output: `{summary['real_project_run_manifest_completed_assertion_output_missing_count']}`",
        f"- Real project run-manifest missing reporting gates: `{summary['real_project_run_manifest_reporting_gate_missing_count']}`",
        f"- Metadata contexts inventoried: `{summary['metadata_project_count']}`",
        f"- Samplesheets inventoried: `{summary['samplesheet_count']}`",
        f"- Missing concrete samplesheet path references: `{summary['missing_samplesheet_path_reference_count']}`",
        f"- Missing template/gated samplesheet path references: `{summary['template_missing_samplesheet_path_reference_count']}`",
        f"- Approval-gated cleanup candidates: `{summary['approval_cleanup_candidate_count']}`",
        f"- Consolidated cleanup candidate records: `{summary['cleanup_candidate_record_count']}`",
        f"- Cleanup candidates by source: `{summary['cleanup_candidate_count_by_source']}`",
        f"- Cleanup candidates by approval stage: `{summary['cleanup_candidate_count_by_approval_stage']}`",
        f"- Unique cleanup filesystem paths: `{summary['cleanup_candidate_unique_filesystem_path_count']}` / `{summary['cleanup_candidate_unique_filesystem_path_size_gb']}` GB",
        f"- Approval-ready unique cleanup filesystem paths: `{summary['cleanup_candidate_approval_ready_unique_filesystem_path_count']}` / `{summary['cleanup_candidate_approval_ready_unique_filesystem_path_size_gb']}` GB",
        f"- Approval-ready cleanup size: `{summary['cleanup_candidate_ready_for_explicit_approval_size_gb']}` GB across `{summary['cleanup_candidate_ready_for_explicit_approval_count']}` records",
        f"- Work-cache review-only listed size: `{summary['cleanup_candidate_work_cache_review_size_gb']}` GB",
        f"- Cleanup size subtotal note: `{summary['cleanup_candidate_size_gb_by_source_note']}`",
        f"- Unique cleanup path note: `{summary['cleanup_candidate_unique_filesystem_path_note']}`",
        f"- Errors: `{summary['error_count']}`",
        f"- Warnings: `{summary['warning_count']}`",
        "",
        "## Objective Evidence Matrix",
        "",
        "This matrix maps the long-running workspace objective to current evidence. A ready or gated row is not a claim that every possible metagenomics tool or database is installed.",
        "",
        "| Objective requirement | Current evidence | State | Next gate |",
        "| --- | --- | --- | --- |",
        f"| Audit current tools, pipelines, databases, results, metadata, and reproduction evidence | `{summary['source_audit_count']}` source audits; max audit age `{summary['max_source_audit_age_minutes']}` minutes; `{summary['error_count']}` roll-up errors. | `CURRENT_WITH_LIMITATIONS` | Refresh audits {FULL_REFRESH_LABELS} before new claims. |",
        f"| Expose future-agent route, database, and task handoff | Future-agent readiness `{summary['future_agent_readiness_status']}`; `{summary['future_agent_matrix_count']}` matrices; `{summary['future_agent_matrix_row_count']}` rows; `{summary['future_agent_ready_or_gated_row_count']}` ready/gated rows; errors/warnings `{summary['future_agent_error_count']}`/`{summary['future_agent_warning_count']}`. | `{summary['future_agent_readiness_status']}` | Use quickstart, capability matrices, and the no-download handoff before expanding setup. |",
        f"| Preserve publication/reproduction evidence | `{summary['publication_reproduction_record_count']}` publication records; `{summary['publication_reproduction_completed_count']}` completed records; `{summary['paper_reproduction_candidate_count']}` paper-manifest candidates. | `CURRENT_WITH_LIMITATIONS` | Use reproduction manifests and reports before adding new publication candidates or downloads. |",
        f"| Preserve manuscript/reporting defensibility | Reporting checklist `{summary['manuscript_reporting_checklist_path']}` is `{summary['manuscript_reporting_checklist_state']}`; `{summary['real_project_methods_checklist_ready_count']}` of `{summary['real_project_count']}` real-project methods checklists are ready with `{summary['real_project_methods_checklist_open_gate_count']}` open gates; completed real-project runs with pending assertions `{summary['real_project_run_manifest_completed_pending_assertion_count']}` and missing assertion outputs `{summary['real_project_run_manifest_completed_assertion_output_missing_count']}`. | `{reporting_state}` | Use the checklist and run-manifest assertion/reporting gates before manuscript-style claims, publication-ready summaries, or downstream methods text. |",
        f"| Move toward `/mnt/storage/db` as shared database root | `{summary['verified_storage_database_count']}` verified storage databases at `{summary['storage_root']}`; `{summary['unregistered_storage_asset_count']}` unregistered storage assets need review, including `{summary['unregistered_storage_recent_asset_count']}` recently modified, `{summary['unregistered_storage_active_process_asset_count']}` with active process evidence, and `{summary['unregistered_storage_review_open_gate_count']}` review-queue open gates; storage usage `{summary['storage_gb']}` GB. | `PARTIAL_VERIFIED_STORAGE` | Optional duplicate database symlink cleanup requires explicit approval; unregistered storage roots need source/version/reuse/owner/stability review before use or cleanup; new databases require project or validation justification. |",
        f"| Keep validated nf-core routes usable | `{summary['routes_with_limitations']}` of `{summary['route_count']}` routes usable with documented limitations. | `PASS_WITH_LIMITATIONS` | Keep route claims limited until primary validations and project-specific database choices are stronger. |",
        f"| Document database and tool decisions | Source classes `{summary['database_source_provenance_class_counts']}`; reuse classes `{summary['database_reuse_terms_class_counts']}`; `{summary['deferred_database_count']}` deferred decisions. | `GATED_AND_DOCUMENTED` | Fill biological reason, input, output, source, size, reuse, and limitation before staging deferred resources. |",
        f"| Preserve metadata/samplesheet reproducibility | `{summary['metadata_project_count']}` metadata contexts; `{summary['samplesheet_count']}` samplesheets; `{summary['missing_samplesheet_path_reference_count']}` concrete missing path refs. | `CONCRETE_PATHS_READY` | Treat `{summary['template_missing_samplesheet_path_reference_count']}` template/gated missing refs as manual gates, not broken real inputs. |",
        f"| Identify removable artifacts without deleting user data | `{summary['approval_cleanup_candidate_count']}` approval-gated candidates inventoried; consolidated cleanup index has `{summary['cleanup_candidate_record_count']}` records and `{summary['cleanup_candidate_unique_filesystem_path_count']}` unique filesystem paths; approval-ready unique path cleanup is `{summary['cleanup_candidate_approval_ready_unique_filesystem_path_size_gb']}` GB across `{summary['cleanup_candidate_approval_ready_unique_filesystem_path_count']}` paths, while work-cache review-only candidates list `{summary['cleanup_candidate_work_cache_review_size_gb']}` GB. | `INVENTORIED_APPROVAL_GATED` | Do not move, delete, prune, or replace anything without the approval boundary in the cleanup packet. |",
        f"| Avoid unnecessary downloads and runs | Install posture `{summary['installation_posture']}`; large database gate `{summary['large_database_install_gate']}`. | `DEFERRED_BY_DESIGN` | Start from project blueprint or validation plan; prefer refresh/audit over installing another resource. |",
        "",
        "## Installation Posture",
        "",
        "This section is the overengineering check. The workspace should make validated metagenomics easier to run and review, not become a full offline mirror of every database and tool.",
        "",
        "| Area | Current stance | Evidence | Practical rule |",
        "| --- | --- | --- | --- |",
        f"| Pipeline routes | `BOUNDED_READY` | `{summary['routes_with_limitations']}` of `{summary['route_count']}` nf-core routes are usable with documented limitations. | Use the wrappers and pinned versions; do not add alternate pipelines before a project needs them. |",
        f"| Shared databases | `PARTIAL_VERIFIED_STORAGE` | `{summary['verified_storage_database_count']}` verified storage databases, `{summary['unregistered_storage_asset_count']}` unregistered storage assets (`{summary['unregistered_storage_recent_asset_count']}` recently modified; `{summary['unregistered_storage_active_process_asset_count']}` with active process evidence; `{summary['unregistered_storage_review_open_gate_count']}` review gates open), and `{summary['deferred_database_count']}` deferred database decisions. | Use existing `/mnt/storage/db` assets only when they answer the question, are documented, and are not still changing; fill source, size, reuse, input, output, and limitation fields before adding more or using unregistered roots. |",
        f"| Large optional resources | `DEFERRED_BY_DESIGN` | Source classes: `{summary['database_source_provenance_class_counts']}`; reuse classes: `{summary['database_reuse_terms_class_counts']}`. | Do not add, update, or select GTDB-Tk, CheckM/CheckM2, BUSCO, CAT, CARD/RGI, DeepARG, antiSMASH, HUMAnN, or similar resources without a project blueprint or validation plan; already-staged resources still need project-specific selection before interpretation. |",
        f"| Metadata and samplesheets | `CONCRETE_PATHS_READY` | `{summary['missing_samplesheet_path_reference_count']}` concrete missing path refs; `{summary['template_missing_samplesheet_path_reference_count']}` template/gated missing path refs. | Treat template or `needs-local-db` placeholders as gates, not broken project inputs; run audit 34 before interpretation or cleanup. |",
        f"| Manuscript/reporting claims | `{reporting_state}` | Checklist `{summary['manuscript_reporting_checklist_path']}`; `{summary['real_project_methods_checklist_ready_count']}` of `{summary['real_project_count']}` real-project methods checklists ready; `{summary['real_project_methods_checklist_open_gate_count']}` checklist open gates; `{summary['real_project_run_manifest_completed_pending_assertion_count']}` completed-run pending assertion gates; `{summary['real_project_run_manifest_reporting_gate_missing_count']}` missing run-manifest reporting gates. | Do not write methods, publication-ready summaries, or broad readiness claims until checklist evidence and run-manifest assertion/reporting gates are reviewed. |",
        f"| Cleanup | `APPROVAL_GATED` | `{summary['approval_cleanup_candidate_count']}` approval-gated cleanup candidates are inventoried; `{summary['cleanup_candidate_ready_for_explicit_approval_count']}` records / `{summary['cleanup_candidate_ready_for_explicit_approval_size_gb']}` GB are approval-ready database symlink actions. | Review generated packets and ask for explicit approval; never delete user data or caches automatically. |",
        "",
        "## Warning Interpretation",
        "",
        "Warnings in this roll-up are reviewer gates, not automatic installation or cleanup triggers. Treat `Errors` greater than zero as blockers. Treat warning-only rows as prompts to inspect the named source audit and keep route claims limited.",
        "",
        "| Signal | Current value | Interpretation | Required response |",
        "| --- | ---: | --- | --- |",
        f"| Errors | `{summary['error_count']}` | `0` means no blocking consolidation failure was found. | Fix errors before launch, cleanup, database download, or route-readiness claims. |",
        f"| Warnings | `{summary['warning_count']}` | Warnings usually mean cleanup candidates, compatibility evidence, deferred database choices, or template/gated placeholders. | Do not convert warnings into tool/database installs; refresh or inspect the source audit named in Issues. |",
        f"| Cleanup candidates | `{summary['approval_cleanup_candidate_count']}` | Inventory only. Approval-ready subset: `{summary['cleanup_candidate_ready_for_explicit_approval_count']}` records / `{summary['cleanup_candidate_ready_for_explicit_approval_size_gb']}` GB, de-duplicated to `{summary['cleanup_candidate_approval_ready_unique_filesystem_path_count']}` filesystem paths / `{summary['cleanup_candidate_approval_ready_unique_filesystem_path_size_gb']}` GB; work-cache review-only listed size: `{summary['cleanup_candidate_work_cache_review_size_gb']}` GB. | Use generated approval packets and require explicit user approval before action. |",
        f"| Deferred databases | `{summary['deferred_database_count']}` | Intentional non-installs until a project blueprint or validation plan proves need. | Record source URL, size, reuse terms, biological reason, input, output, and limitation before staging. |",
        f"| Unregistered storage assets | `{summary['unregistered_storage_asset_count']}` | Present under `/mnt/storage/db` but not represented by concrete manifest records; `{summary['unregistered_storage_recent_asset_count']}` modified within `{summary['unregistered_storage_recent_threshold_minutes']}` minutes; `{summary['unregistered_storage_active_process_asset_count']}` have active process evidence; review queue has `{summary['unregistered_storage_review_open_gate_count']}` open gates. | Review source, version/build, checksum, reuse terms, owner, biological reason, limitation, and modification stability before use, cleanup, or verified status. |",
        "",
        "## Source Audits",
        "",
        "| Source | Status | Timestamp UTC | Age min | Freshness | Errors | Warnings | Cleanup candidates | Refresh command |",
        "| --- | --- | --- | ---: | --- | ---: | ---: | ---: | --- |",
    ]
    for row in result["source_audits"]:
        lines.append(
            f"| {row['title']} | `{row['status']}` | `{row['timestamp_utc']}` | {row.get('source_audit_age_minutes', '')} | `{row.get('source_audit_freshness', '')}` | {row['error_count']} | {row['warning_count']} | {row['cleanup_candidate_count']} | `{row['refresh_command']}` |"
        )
    lines.extend([
        "",
        "## Reproduction Evidence",
        "",
        "This section summarizes existing bounded paper and publication reproduction evidence. It is not permission to download the next runnable dataset without the usual blueprint, disk, source, and reuse gates.",
        "",
        "| Evidence | Status | Records | Completed | Runnable | Bounded download GB | Status detail | Code screening | Source |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |",
    ])
    for row in result["reproduction_evidence"]:
        lines.append(
            f"| `{row['evidence']}` | `{row['status']}` | {row['record_count']} | {row['completed_count']} | {row['runnable_count']} | {row['bounded_download_gb']} | `{row['status_detail']}` | `{row['code_screening_detail']}` | `{row['source']}` |"
        )
    if not result["reproduction_evidence"]:
        lines.append("| none | `MISSING` | 0 | 0 | 0 | 0 | no reproduction audit summaries found |  |  |")
    lines.extend([
        "",
        "## Route Readiness",
        "",
        "| Route | Status | Pinned | Best validation | Basis | Biological reports | Caveat | Next action |",
        "| --- | --- | --- | --- | --- | ---: | --- | --- |",
    ])
    for row in result["routes"]:
        validation = f"{row['best_validation_status']} {row['best_validation_version']} ({row.get('best_validation_mode', '')})"
        lines.append(
            f"| `{row['route']}` | `{row['route_status']}` | `{row['pinned_version']}` | `{validation}` | `{row.get('validation_basis', '')}` | {row['biological_report_count']} | {row.get('technical_caveat', '')} | {row.get('next_validation_action', '')} |"
        )
    lines.extend(["", "## Database Position", "", "| Database | Route | Readiness | Source class | Reuse class | Target exists | Target size GB | Next action |", "| --- | --- | --- | --- | --- | --- | ---: | --- |"])
    for row in result["databases"]:
        lines.append(
            f"| `{row['database_id']}` | `{row['route']}` | `{row['readiness']}` | `{row.get('source_provenance_class', '')}` | `{row.get('reuse_terms_class', '')}` | `{row['target_exists']}` | {row['target_size_gb']} | {row['next_action']} |"
        )
    deferred = [row for row in result["databases"] if row.get("readiness") == "DEFERRED_UNTIL_PROJECT_NEED"]
    if deferred:
        lines.extend(
            [
                "",
                "## Deferred Database Gates",
                "",
                "These are intentional non-installs. Do not download them until a project blueprint or validation plan fills the required source, size, reuse, input, output, and limitation evidence.",
                "",
                "| Database | Route | Biological reason | Input required | Interpreted output | Expected disk | Source/reuse state |",
                "| --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for row in deferred:
            lines.append(
                "| `{database_id}` | `{route}` | {biological_reason} | {input_required} | {interpreted_output} | {expected_disk_gb} | {source_url}; {license_or_reuse} |".format(**row)
            )
    lines.extend(["", "## Project Readiness", ""])
    if result["project_readiness"]:
        lines.extend(["| Project | Class | Blueprint | Methods rows | Methods open gates | Run rows | Assertion status counts | Completed assertion gaps | Reporting gate gaps | Readiness | Rows | Eligible routes | Issues |", "| --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: | --- | ---: | --- | ---: |"])
        for row in result["project_readiness"]:
            completed_assertion_gaps = intish(row.get("run_manifest_completed_pending_assertion_count", 0)) + intish(
                row.get("run_manifest_completed_assertion_output_missing_count", 0)
            )
            lines.append(
                f"| `{row['project']}` | `{row['project_class']}` | `{row.get('blueprint_status', '')}` | {row.get('methods_checklist_rows', '')} | {row.get('methods_checklist_open_gate_count', '')} | {row.get('run_manifest_rows', '')} | `{row.get('run_manifest_assertion_status_counts', '')}` | {completed_assertion_gaps} | {row.get('run_manifest_reporting_gate_missing_count', '')} | `{row['status']}` | {row['row_count']} | {row['eligible_routes']} | {row['issue_count']} |"
            )
    else:
        lines.append("No project readiness records found.")
    lines.extend(["", "## Approval Gates", "", "| Gate | Candidates | Scope | Next action |", "| --- | ---: | --- | --- |"])
    for row in result["cleanup_gates"]:
        lines.append(f"| `{row['gate']}` | {row['candidate_count']} | {row['size_or_scope']} | {row['next_action']} |")
    lines.extend(["", "## Next Actions", ""])
    for row in result["next_actions"]:
        lines.append(f"- `{row['priority']}` `{row['area']}`: {row['action']}")
    lines.extend(["", "## Issues", ""])
    if result["issues"]:
        for issue in result["issues"]:
            lines.append(f"- `{issue['severity']}` `{issue['code']}` `{issue.get('source', issue.get('area', ''))}`: {issue['message']}")
    else:
        lines.append("No issues found.")
    lines.extend(
        [
            "",
            "## Report Files",
            "",
            f"- JSON: `{result['outputs']['json']}`",
            f"- Source audits TSV: `{result['outputs']['source_audits']}`",
            f"- Routes TSV: `{result['outputs']['routes']}`",
            f"- Databases TSV: `{result['outputs']['databases']}`",
            f"- Reproduction evidence TSV: `{result['outputs']['reproduction_evidence']}`",
            f"- Project readiness TSV: `{result['outputs']['project_readiness']}`",
            f"- Cleanup gates TSV: `{result['outputs']['cleanup_gates']}`",
            f"- Cleanup candidates TSV: `{result['outputs']['cleanup_candidates']}`",
            f"- Next actions TSV: `{result['outputs']['next_actions']}`",
            f"- Cleanup review packet: `{result['outputs']['cleanup_packet']}`",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    outdir = args.outdir if args.outdir.is_absolute() else root / args.outdir
    source_records, payloads, issues = audit_source_records(root)
    routes = route_records(payloads)
    databases = database_records(payloads)
    reproduction = reproduction_records(payloads)
    cleanup_gates = cleanup_gate_records(payloads)
    projects = project_readiness_records(root)
    next_actions = next_action_records(payloads, projects)
    cleanup_candidates = cleanup_candidate_records(outdir)

    verified_storage_database_count = sum(1 for row in databases if row["readiness"] == "VERIFIED_STORAGE")
    planned_database_count = sum(1 for row in databases if row["readiness"] == "PLANNED_NOT_INSTALLED")
    deferred_database_count = sum(1 for row in databases if row["readiness"] == "DEFERRED_UNTIL_PROJECT_NEED")
    deferred_source_candidate_count = sum(
        1
        for row in databases
        if row.get("source_provenance_class") == "DEFERRED_SOURCE_CANDIDATE_RECORDED"
    )
    database_source_provenance_class_counts = count_values(databases, "source_provenance_class")
    database_reuse_terms_class_counts = count_values(databases, "reuse_terms_class")
    approval_cleanup_candidate_count = sum(intish(row["candidate_count"]) for row in cleanup_gates if row["approval_required"])
    cleanup_candidate_count_by_source = count_values(cleanup_candidates, "source")
    cleanup_candidate_count_by_approval_stage = count_values(cleanup_candidates, "approval_stage")
    cleanup_candidate_size_gb_by_source: dict[str, float] = {}
    for row in cleanup_candidates:
        source = str(row.get("source", ""))
        if not source:
            continue
        cleanup_candidate_size_gb_by_source[source] = round(
            cleanup_candidate_size_gb_by_source.get(source, 0.0) + numeric(row.get("size_gb"), 0.0),
            3,
        )
    cleanup_candidate_size_gb_by_source = dict(sorted(cleanup_candidate_size_gb_by_source.items()))
    cleanup_candidate_ready_for_explicit_approval_count = sum(
        1 for row in cleanup_candidates if row.get("approval_stage") == "READY_FOR_EXPLICIT_APPROVAL"
    )
    cleanup_candidate_ready_for_explicit_approval_size_gb = round(
        sum(
            numeric(row.get("size_gb"), 0.0)
            for row in cleanup_candidates
            if row.get("approval_stage") == "READY_FOR_EXPLICIT_APPROVAL"
        ),
        3,
    )
    cleanup_candidate_work_cache_review_size_gb = round(
        sum(numeric(row.get("size_gb"), 0.0) for row in cleanup_candidates if row.get("source") == "work_cache"),
        3,
    )
    cleanup_candidate_unique_path_stats = unique_filesystem_path_stats(cleanup_candidates)
    cleanup_candidate_approval_ready_unique_path_stats = unique_filesystem_path_stats(
        cleanup_candidates, approval_stage="READY_FOR_EXPLICIT_APPROVAL"
    )
    route_count = len(routes)
    routes_with_limitations = sum(1 for row in routes if row.get("route_status") == "PASS_WITH_LIMITATIONS")
    real_project_count = sum(1 for row in projects if row["project_class"] == "real_project")
    real_project_blueprint_pass_count = sum(
        1 for row in projects if row["project_class"] == "real_project" and row.get("blueprint_status") == "PASS"
    )
    real_project_methods_checklist_ready_count = sum(
        1
        for row in projects
        if row["project_class"] == "real_project"
        and intish(row.get("methods_checklist_rows", 0)) > 0
        and intish(row.get("methods_checklist_open_gate_count", 0)) == 0
    )
    real_project_methods_checklist_open_gate_count = sum(
        intish(row.get("methods_checklist_open_gate_count", 0))
        for row in projects
        if row["project_class"] == "real_project"
    )
    real_project_methods_checklist_missing_count = sum(
        1
        for row in projects
        if row["project_class"] == "real_project" and intish(row.get("methods_checklist_rows", 0)) == 0
    )
    real_project_run_manifest_rows = sum(
        intish(row.get("run_manifest_rows", 0)) for row in projects if row["project_class"] == "real_project"
    )
    real_project_run_manifest_pending_assertion_count = sum(
        intish(row.get("run_manifest_assertion_pending_count", 0))
        for row in projects
        if row["project_class"] == "real_project"
    )
    real_project_run_manifest_completed_pending_assertion_count = sum(
        intish(row.get("run_manifest_completed_pending_assertion_count", 0))
        for row in projects
        if row["project_class"] == "real_project"
    )
    real_project_run_manifest_completed_assertion_output_missing_count = sum(
        intish(row.get("run_manifest_completed_assertion_output_missing_count", 0))
        for row in projects
        if row["project_class"] == "real_project"
    )
    real_project_run_manifest_reporting_gate_missing_count = sum(
        intish(row.get("run_manifest_reporting_gate_missing_count", 0))
        for row in projects
        if row["project_class"] == "real_project"
    )
    real_project_run_manifest_assertion_command_missing_count = sum(
        intish(row.get("run_manifest_assertion_command_missing_count", 0))
        for row in projects
        if row["project_class"] == "real_project"
    )
    real_project_run_manifest_missing_gate_column_count = sum(
        intish(row.get("run_manifest_missing_gate_column_count", 0))
        for row in projects
        if row["project_class"] == "real_project"
    )
    future_agent_summary = payloads.get("future_agent_readiness", {}).get("summary", {})
    shared_database_summary = payloads.get("shared_databases", {}).get("summary", {})
    metadata_summary = payloads.get("metadata_inventory", {}).get("summary", {})
    paper_summary = payloads.get("paper_reproduction", {}).get("summary", {})
    publication_summary = payloads.get("publication_registry", {}).get("summary", {})
    workspace_gb = du_gb(root)
    storage_gb = du_gb(args.storage_root)
    workspace_filesystem = filesystem_gb(root)
    storage_filesystem = filesystem_gb(args.storage_root)
    manuscript_reporting_checklist = root / "docs" / "manuscript_reporting_checklist.md"
    manuscript_reporting_checklist_present = manuscript_reporting_checklist.exists()
    manuscript_reporting_checklist_state = (
        "AVAILABLE_REVIEW_GATE" if manuscript_reporting_checklist_present else "MISSING_REVIEW_GATE"
    )

    generated_at = datetime.now(timezone.utc)
    generated_at_text = generated_at.isoformat(timespec="seconds")
    annotate_source_audit_records(source_records, generated_at, args.max_source_audit_age_minutes)
    freshness = source_audit_freshness(source_records, generated_at)

    if freshness["missing_source_audit_timestamp_count"]:
        issues.append(
            {
                "severity": "WARN",
                "code": "source_audit_missing_timestamp",
                "source": "source_audits",
                "message": f"{freshness['missing_source_audit_timestamp_count']} source audits are missing parseable timestamps",
            }
        )
    max_source_age = freshness["max_source_audit_age_minutes"]
    if max_source_age is not None and max_source_age > args.max_source_audit_age_minutes:
        issues.append(
            {
                "severity": "WARN",
                "code": "source_audit_stale",
                "source": "source_audits",
                "message": (
                    f"oldest source audit is {max_source_age} minutes old; "
                    f"refresh audits {FULL_REFRESH_LABELS} before making claims"
                ),
            }
        )

    if numeric(workspace_gb, 0.0) >= args.workspace_cap_gb:
        issues.append(
            {
                "severity": "ERROR",
                "code": "workspace_over_cap",
                "source": "disk",
                "message": f"workspace is at or above {args.workspace_cap_gb} GB soft cap",
            }
        )
    if real_project_count == 0:
        issues.append(
            {
                "severity": "WARN",
                "code": "no_real_project_readiness_record",
                "source": "project_readiness",
                "message": "no real project readiness report is available; create a blueprint before real analysis",
            }
        )
    recent_unregistered_count = intish(shared_database_summary.get("unregistered_storage_recent_asset_count", 0))
    if recent_unregistered_count:
        issues.append(
            {
                "severity": "WARN",
                "code": "unregistered_storage_assets_recently_modified",
                "source": "shared_databases",
                "message": (
                    f"{recent_unregistered_count} unregistered storage asset(s) were recently modified: "
                    f"{shared_database_summary.get('unregistered_storage_recent_asset_names', '')}"
                ),
            }
        )
    active_unregistered_process_count = intish(shared_database_summary.get("unregistered_storage_active_process_asset_count", 0))
    if active_unregistered_process_count:
        issues.append(
            {
                "severity": "WARN",
                "code": "unregistered_storage_assets_active_processes",
                "source": "shared_databases",
                "message": (
                    f"{active_unregistered_process_count} unregistered storage asset(s) have active process evidence: "
                    f"{shared_database_summary.get('unregistered_storage_active_process_asset_names', '')}"
                ),
            }
        )
    unregistered_review_open_count = intish(shared_database_summary.get("unregistered_storage_review_open_gate_count", 0))
    if unregistered_review_open_count:
        issues.append(
            {
                "severity": "WARN",
                "code": "unregistered_storage_review_open_gates",
                "source": "shared_databases",
                "message": (
                    f"{unregistered_review_open_count} unregistered storage asset review gate(s) remain open; "
                    "do not use or clean up those assets until source/version/checksum/reuse/purpose are documented"
                ),
            }
        )
    if not manuscript_reporting_checklist_present:
        issues.append(
            {
                "severity": "WARN",
                "code": "manuscript_reporting_checklist_missing",
                "source": "reporting",
                "message": "docs/manuscript_reporting_checklist.md is missing; manuscript-style claims lack the expected reporting gate",
            }
        )
    for row in projects:
        if row["project_class"] == "real_project" and row.get("blueprint_status") != "PASS":
            issues.append(
                {
                    "severity": "WARN",
                    "code": "real_project_blueprint_has_manual_gate",
                    "source": "project_blueprint",
                    "message": f"{row['project']} blueprint status is {row.get('blueprint_status') or 'missing'}",
                }
            )
        if row["project_class"] == "real_project" and row["status"] != "PASS":
            issues.append(
                {
                    "severity": "WARN",
                    "code": "real_project_has_manual_gate",
                    "source": "project_readiness",
                    "message": f"{row['project']} readiness status is {row['status'] or 'missing'}",
                }
            )
        if row["project_class"] == "real_project" and intish(row.get("methods_checklist_rows", 0)) == 0:
            issues.append(
                {
                    "severity": "WARN",
                    "code": "real_project_methods_checklist_not_audited",
                    "source": "project_blueprint",
                    "message": f"{row['project']} blueprint audit does not report methods checklist rows; rerun script 24",
                }
            )
        if row["project_class"] == "real_project" and intish(row.get("methods_checklist_open_gate_count", 0)) > 0:
            issues.append(
                {
                    "severity": "WARN",
                    "code": "real_project_methods_checklist_has_open_gates",
                    "source": "project_blueprint",
                    "message": (
                        f"{row['project']} methods checklist has "
                        f"{row.get('methods_checklist_open_gate_count')} open gate(s)"
                    ),
                }
            )
        if row["project_class"] == "real_project" and intish(row.get("run_manifest_missing_gate_column_count", 0)) > 0:
            issues.append(
                {
                    "severity": "WARN",
                    "code": "real_project_run_manifest_missing_gate_columns",
                    "source": "project_blueprint",
                    "message": f"{row['project']} run manifest is missing assertion/reporting gate columns",
                }
            )
        if row["project_class"] == "real_project" and intish(row.get("run_manifest_completed_pending_assertion_count", 0)) > 0:
            issues.append(
                {
                    "severity": "WARN",
                    "code": "real_project_completed_run_assertion_pending",
                    "source": "project_blueprint",
                    "message": (
                        f"{row['project']} has "
                        f"{row.get('run_manifest_completed_pending_assertion_count')} completed run(s) with pending assertion status"
                    ),
                }
            )
        if row["project_class"] == "real_project" and intish(row.get("run_manifest_completed_assertion_output_missing_count", 0)) > 0:
            issues.append(
                {
                    "severity": "WARN",
                    "code": "real_project_completed_run_assertion_output_missing",
                    "source": "project_blueprint",
                    "message": (
                        f"{row['project']} has "
                        f"{row.get('run_manifest_completed_assertion_output_missing_count')} completed asserted run(s) with missing assertion output"
                    ),
                }
            )
        if row["project_class"] == "real_project" and intish(row.get("run_manifest_reporting_gate_missing_count", 0)) > 0:
            issues.append(
                {
                    "severity": "WARN",
                    "code": "real_project_run_manifest_reporting_gate_missing",
                    "source": "project_blueprint",
                    "message": (
                        f"{row['project']} has "
                        f"{row.get('run_manifest_reporting_gate_missing_count')} run-manifest row(s) without a reporting gate"
                    ),
                }
            )
        if row["project_class"] == "real_project" and intish(row.get("run_manifest_assertion_command_missing_count", 0)) > 0:
            issues.append(
                {
                    "severity": "WARN",
                    "code": "real_project_run_manifest_assertion_command_missing",
                    "source": "project_blueprint",
                    "message": (
                        f"{row['project']} has "
                        f"{row.get('run_manifest_assertion_command_missing_count')} run-manifest row(s) without an existing assertion command"
                    ),
                }
            )

    errors = sum(1 for issue in issues if issue["severity"] == "ERROR")
    warnings = sum(1 for issue in issues if issue["severity"] == "WARN")
    status = "FAIL" if errors else "PASS_WITH_LIMITATIONS" if warnings else "PASS"
    installation_posture = (
        "BLOCKED_REVIEW_REQUIRED"
        if errors
        else "BOUNDED_NFCORE_READY_WITH_DEFERRED_INSTALL_GATES"
        if deferred_database_count
        else "READY_WITH_NO_DEFERRED_DATABASE_GATES"
    )
    outputs = {
        "json": str(outdir / "comprehensive_workspace_readiness.json"),
        "markdown": str(outdir / "comprehensive_workspace_readiness.md"),
        "source_audits": str(outdir / "comprehensive_workspace_readiness_source_audits.tsv"),
        "routes": str(outdir / "comprehensive_workspace_readiness_routes.tsv"),
        "databases": str(outdir / "comprehensive_workspace_readiness_databases.tsv"),
        "reproduction_evidence": str(outdir / "comprehensive_workspace_readiness_reproduction_evidence.tsv"),
        "project_readiness": str(outdir / "comprehensive_workspace_readiness_project_readiness.tsv"),
        "cleanup_gates": str(outdir / "comprehensive_workspace_readiness_cleanup_gates.tsv"),
        "next_actions": str(outdir / "comprehensive_workspace_readiness_next_actions.tsv"),
        "cleanup_candidates": str(outdir / "comprehensive_workspace_readiness_cleanup_candidates.tsv"),
        "cleanup_packet": str(outdir / "cleanup_review_packet.md"),
    }
    summary = {
        "status": status,
        "timestamp_utc": generated_at_text,
        **freshness,
        "source_audit_stale_after_minutes": args.max_source_audit_age_minutes,
        "workspace_gb": workspace_gb,
        "workspace_cap_gb": args.workspace_cap_gb,
        "workspace_filesystem_size_gb": workspace_filesystem["size_gb"],
        "workspace_filesystem_available_gb": workspace_filesystem["available_gb"],
        "workspace_filesystem_use_percent": workspace_filesystem["use_percent"],
        "storage_root": str(args.storage_root),
        "storage_gb": storage_gb,
        "storage_filesystem_size_gb": storage_filesystem["size_gb"],
        "storage_filesystem_available_gb": storage_filesystem["available_gb"],
        "storage_filesystem_use_percent": storage_filesystem["use_percent"],
        "source_audit_count": len(source_records),
        "future_agent_readiness_status": future_agent_summary.get("status", "MISSING"),
        "future_agent_matrix_count": intish(future_agent_summary.get("matrix_count", 0)),
        "future_agent_matrix_row_count": intish(future_agent_summary.get("matrix_row_count", 0)),
        "future_agent_ready_or_gated_row_count": intish(future_agent_summary.get("ready_or_gated_row_count", 0)),
        "future_agent_error_count": intish(future_agent_summary.get("error_count", 0)),
        "future_agent_warning_count": intish(future_agent_summary.get("warning_count", 0)),
        "installation_posture": installation_posture,
        "large_database_install_gate": "project_blueprint_or_validation_plan_required",
        "default_database_policy": "use_verified_storage_assets_when_biologically_justified_and_defer_other_databases",
        "manuscript_reporting_checklist_path": relpath(manuscript_reporting_checklist, root),
        "manuscript_reporting_checklist_present": manuscript_reporting_checklist_present,
        "manuscript_reporting_checklist_state": manuscript_reporting_checklist_state,
        "manuscript_reporting_gate": "required_before_manuscript_style_or_publication_ready_claims",
        "route_count": route_count,
        "routes_with_limitations": routes_with_limitations,
        "verified_storage_database_count": verified_storage_database_count,
        "planned_database_count": planned_database_count,
        "deferred_database_count": deferred_database_count,
        "deferred_source_candidate_count": deferred_source_candidate_count,
        "unregistered_storage_asset_count": shared_database_summary.get("unregistered_storage_asset_count", 0),
        "unregistered_storage_asset_size_gb": shared_database_summary.get("unregistered_storage_asset_size_gb", 0),
        "unregistered_storage_asset_note": shared_database_summary.get("unregistered_storage_asset_note", ""),
        "unregistered_storage_recent_threshold_minutes": shared_database_summary.get("unregistered_storage_recent_threshold_minutes", 0),
        "unregistered_storage_recent_asset_count": shared_database_summary.get("unregistered_storage_recent_asset_count", 0),
        "unregistered_storage_recent_asset_names": shared_database_summary.get("unregistered_storage_recent_asset_names", ""),
        "shared_storage_active_process_count": shared_database_summary.get("shared_storage_active_process_count", 0),
        "unregistered_storage_active_process_asset_count": shared_database_summary.get("unregistered_storage_active_process_asset_count", 0),
        "unregistered_storage_active_process_asset_names": shared_database_summary.get("unregistered_storage_active_process_asset_names", ""),
        "unregistered_storage_active_process_note": shared_database_summary.get("unregistered_storage_active_process_note", ""),
        "unregistered_storage_review_manifest": shared_database_summary.get("unregistered_storage_review_manifest", ""),
        "unregistered_storage_review_record_count": shared_database_summary.get("unregistered_storage_review_record_count", 0),
        "unregistered_storage_review_missing_record_count": shared_database_summary.get("unregistered_storage_review_missing_record_count", 0),
        "unregistered_storage_review_open_gate_count": shared_database_summary.get("unregistered_storage_review_open_gate_count", 0),
        "unregistered_storage_review_documented_count": shared_database_summary.get("unregistered_storage_review_documented_count", 0),
        "unregistered_storage_review_note": shared_database_summary.get("unregistered_storage_review_note", ""),
        "database_source_provenance_class_counts": database_source_provenance_class_counts,
        "database_reuse_terms_class_counts": database_reuse_terms_class_counts,
        "paper_reproduction_candidate_count": paper_summary.get("candidate_count", 0),
        "paper_reproduction_selected_download_gb": paper_summary.get("selected_download_gb", 0),
        "publication_reproduction_record_count": publication_summary.get("publication_records", 0),
        "publication_reproduction_completed_count": publication_summary.get("completed_records", 0),
        "publication_reproduction_runnable_count": publication_summary.get("runnable_records", 0),
        "publication_reproduction_runnable_download_gb": publication_summary.get("runnable_download_gb", 0),
        "publication_reproduction_status_counts": publication_summary.get("status_counts", {}),
        "publication_reproduction_code_screening_counts": publication_summary.get("code_screening_counts", {}),
        "real_project_count": real_project_count,
        "real_project_blueprint_pass_count": real_project_blueprint_pass_count,
        "real_project_methods_checklist_ready_count": real_project_methods_checklist_ready_count,
        "real_project_methods_checklist_open_gate_count": real_project_methods_checklist_open_gate_count,
        "real_project_methods_checklist_missing_count": real_project_methods_checklist_missing_count,
        "real_project_run_manifest_rows": real_project_run_manifest_rows,
        "real_project_run_manifest_pending_assertion_count": real_project_run_manifest_pending_assertion_count,
        "real_project_run_manifest_completed_pending_assertion_count": real_project_run_manifest_completed_pending_assertion_count,
        "real_project_run_manifest_completed_assertion_output_missing_count": real_project_run_manifest_completed_assertion_output_missing_count,
        "real_project_run_manifest_reporting_gate_missing_count": real_project_run_manifest_reporting_gate_missing_count,
        "real_project_run_manifest_assertion_command_missing_count": real_project_run_manifest_assertion_command_missing_count,
        "real_project_run_manifest_missing_gate_column_count": real_project_run_manifest_missing_gate_column_count,
        "metadata_project_count": metadata_summary.get("project_count", 0),
        "samplesheet_count": metadata_summary.get("samplesheet_count", 0),
        "missing_samplesheet_path_reference_count": metadata_summary.get("missing_samplesheet_path_reference_count", 0),
        "template_missing_samplesheet_path_reference_count": metadata_summary.get("template_missing_samplesheet_path_reference_count", 0),
        "approval_cleanup_candidate_count": approval_cleanup_candidate_count,
        "cleanup_candidate_record_count": len(cleanup_candidates),
        "cleanup_candidate_count_by_source": cleanup_candidate_count_by_source,
        "cleanup_candidate_count_by_approval_stage": cleanup_candidate_count_by_approval_stage,
        "cleanup_candidate_size_gb_by_source": cleanup_candidate_size_gb_by_source,
        "cleanup_candidate_size_gb_by_source_note": "source subtotals are not additive; shared_databases and database_symlink_plan can describe the same database candidates, and Docker tag sizes are not included as numeric GB",
        "cleanup_candidate_unique_filesystem_path_count": cleanup_candidate_unique_path_stats["count"],
        "cleanup_candidate_unique_filesystem_path_size_gb": cleanup_candidate_unique_path_stats["size_gb"],
        "cleanup_candidate_approval_ready_unique_filesystem_path_count": cleanup_candidate_approval_ready_unique_path_stats["count"],
        "cleanup_candidate_approval_ready_unique_filesystem_path_size_gb": cleanup_candidate_approval_ready_unique_path_stats["size_gb"],
        "cleanup_candidate_unique_filesystem_path_note": "deduplicated by absolute filesystem path using the largest numeric size for repeated paths; excludes Docker tags and other non-path identifiers",
        "cleanup_candidate_ready_for_explicit_approval_count": cleanup_candidate_ready_for_explicit_approval_count,
        "cleanup_candidate_ready_for_explicit_approval_size_gb": cleanup_candidate_ready_for_explicit_approval_size_gb,
        "cleanup_candidate_work_cache_review_size_gb": cleanup_candidate_work_cache_review_size_gb,
        "error_count": errors,
        "warning_count": warnings,
    }
    result = {
        "summary": summary,
        "issues": issues,
        "source_audits": source_records,
        "routes": routes,
        "databases": databases,
        "reproduction_evidence": reproduction,
        "project_readiness": projects,
        "cleanup_gates": cleanup_gates,
        "cleanup_candidates": cleanup_candidates,
        "next_actions": next_actions,
        "outputs": outputs,
    }
    if not args.no_write:
        outdir.mkdir(parents=True, exist_ok=True)
        Path(outputs["json"]).write_text(json.dumps(result, indent=2) + "\n")
        write_markdown(Path(outputs["markdown"]), result)
        write_tsv(Path(outputs["source_audits"]), source_records)
        write_tsv(Path(outputs["routes"]), routes)
        write_tsv(Path(outputs["databases"]), databases)
        write_tsv(Path(outputs["reproduction_evidence"]), reproduction)
        write_tsv(Path(outputs["project_readiness"]), projects)
        write_tsv(Path(outputs["cleanup_gates"]), cleanup_gates)
        write_tsv(Path(outputs["cleanup_candidates"]), cleanup_candidates)
        write_tsv(Path(outputs["next_actions"]), next_actions)
        write_cleanup_packet(Path(outputs["cleanup_packet"]), result, root)
    if args.json:
        print(json.dumps({"summary": summary, "issues": issues}, indent=2))
    else:
        print(f"Status: {status}")
        print(f"Errors: {errors}")
        print(f"Warnings: {warnings}")
        if not args.no_write:
            print(f"Report: {outputs['markdown']}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

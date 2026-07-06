#!/usr/bin/env python3
"""Audit shared database manifests, storage targets, and database sheets."""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "01_metadata" / "_shared_databases" / "shared_database_relocation_manifest.tsv"
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_consolidation"
DEFAULT_STORAGE_ROOT = Path("/mnt/storage/db")
DEFAULT_RECENT_STORAGE_MINUTES = 60.0
DEFAULT_UNREGISTERED_REVIEW = ROOT / "01_metadata" / "_shared_databases" / "unregistered_storage_asset_review.tsv"
IGNORED_STORAGE_ROOT_NAMES = {"_workspace_backups"}
REQUIRED_REVIEW_COLUMNS = {
    "asset_name",
    "storage_path",
    "review_status",
    "intended_action",
    "owner_or_source",
    "biological_question",
    "route_candidate",
    "input_required",
    "interpreted_output",
    "version_or_build",
    "source_url",
    "license_or_reuse",
    "checksum_or_manifest",
    "expected_disk_gb",
    "limitation",
    "next_action",
    "last_reviewed_utc",
    "notes",
}
REVIEW_DETAIL_COLUMNS = (
    "owner_or_source",
    "biological_question",
    "input_required",
    "interpreted_output",
    "version_or_build",
    "source_url",
    "license_or_reuse",
    "checksum_or_manifest",
    "expected_disk_gb",
    "limitation",
    "next_action",
)
ALLOWED_REVIEW_STATUSES = {
    "REVIEW_REQUIRED",
    "DOCUMENTED_EXTERNAL_DO_NOT_USE",
    "CANDIDATE_FOR_SHARED_MANIFEST",
    "PROMOTED_TO_SHARED_MANIFEST",
    "IGNORE_EXTERNAL_ASSET",
    "BLOCKED",
}
REQUIRED_COLUMNS = {
    "database_id",
    "route",
    "current_path",
    "target_path",
    "status",
    "current_size",
    "biological_reason",
    "input_required",
    "interpreted_output",
    "version_or_build",
    "expected_disk_gb",
    "source_url",
    "license_or_reuse",
    "provenance",
    "next_action",
    "limitation",
}
DEFERRED_STATUS_PREFIXES = ("NOT_INSTALLED", "DEFER")


def classify_source_provenance(row: dict[str, str], is_deferred: bool) -> str:
    source = row.get("source_url", "").strip()
    if not source:
        return "MISSING_SOURCE"
    source_lower = source.lower()
    has_url = "http://" in source_lower or "https://" in source_lower or "ftp://" in source_lower
    if is_deferred:
        if "tbd" in source_lower or "before download" in source_lower:
            return "DEFERRED_SOURCE_GATE"
        if has_url:
            return "DEFERRED_SOURCE_CANDIDATE_RECORDED"
        return "DEFERRED_SOURCE_NOTE_RECORDED"
    if source.startswith("LOCAL_SOURCE_BUNDLE_NO_REMOTE_URL_RECORDED"):
        return "LOCAL_SOURCE_BUNDLE_ONLY"
    if "tbd" in source_lower:
        return "INSTALLED_SOURCE_TBD"
    if has_url:
        return "REMOTE_SOURCE_RECORDED"
    if "see provenance" in source_lower:
        return "WEAK_SOURCE_POINTER"
    return "SOURCE_NOTE_RECORDED"


def classify_reuse_terms(row: dict[str, str], is_deferred: bool) -> str:
    reuse = row.get("license_or_reuse", "").strip()
    if not reuse:
        return "MISSING_REUSE_TERMS"
    reuse_lower = reuse.lower()
    if is_deferred and ("tbd" in reuse_lower or "before download" in reuse_lower):
        return "DEFERRED_REUSE_GATE"
    if "tbd" in reuse_lower:
        return "INSTALLED_REUSE_TBD"
    review_tokens = (
        "review",
        "verify",
        "before publication",
        "before redistribution",
        "permission",
        "authorization",
        "commercial",
        "prohibited",
        "patent",
        "restrictions",
    )
    if any(token in reuse_lower for token in review_tokens):
        return "REUSE_REVIEW_REQUIRED"
    if any(token in reuse_lower for token in ("cc-by", "creative commons", "public domain")):
        return "LICENSE_RECORDED"
    return "REUSE_NOTE_RECORDED"


def count_values(rows: list[dict[str, object]], field: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        value = str(row.get(field, ""))
        if not value:
            continue
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit shared database relocation and readiness manifests.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Shared database relocation manifest TSV.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--storage-root", type=Path, default=DEFAULT_STORAGE_ROOT, help="Shared database storage root.")
    parser.add_argument(
        "--unregistered-review",
        type=Path,
        default=DEFAULT_UNREGISTERED_REVIEW,
        help="TSV review queue for unregistered storage roots; records review state without promoting assets to verified databases.",
    )
    parser.add_argument(
        "--recent-storage-minutes",
        type=float,
        default=DEFAULT_RECENT_STORAGE_MINUTES,
        help="Mark unregistered storage roots as recently modified when their newest file is no older than this many minutes.",
    )
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    parser.add_argument("--no-write", action="store_true", help="Run checks without writing report files.")
    args = parser.parse_args()
    if args.recent_storage_minutes < 0:
        parser.error("--recent-storage-minutes must be non-negative")
    return args


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def path_or_none(value: str) -> Path | None:
    if not value or value in {"NA", "TBD"} or "<" in value or ">" in value:
        return None
    return Path(value)


def du_bytes(path: Path) -> int | None:
    if not path.exists() and not path.is_symlink():
        return None
    if path.is_symlink():
        path = path.resolve(strict=False)
        if not path.exists():
            return None
    try:
        result = subprocess.run(["du", "-s", "-B1", str(path)], check=True, text=True, capture_output=True)
        return int(result.stdout.split()[0])
    except (OSError, subprocess.CalledProcessError, ValueError, IndexError):
        return None


def format_gb(size: int | None) -> float | None:
    if size is None:
        return None
    return round(size / (1024**3), 3)


def normalize_command(value: str, max_len: int = 500) -> str:
    compact = " ".join(value.split())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3] + "..."


def active_storage_processes(storage_root: Path) -> list[dict[str, object]]:
    try:
        result = subprocess.run(["ps", "-eo", "pid=,etime=,cmd="], check=True, text=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    records: list[dict[str, object]] = []
    storage_text = str(storage_root)
    current_pid = os.getpid()
    for line in result.stdout.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        pid_text, elapsed, command = parts
        try:
            pid = int(pid_text)
        except ValueError:
            continue
        if pid == current_pid or storage_text not in command:
            continue
        records.append(
            {
                "pid": pid,
                "elapsed": elapsed,
                "command": normalize_command(command),
            }
        )
    return records


def latest_file_mtime(path: Path) -> float | None:
    if not path.exists() and not path.is_symlink():
        return None
    latest: float | None = None

    def update(candidate: Path) -> None:
        nonlocal latest
        try:
            mtime = candidate.stat().st_mtime
        except OSError:
            return
        latest = mtime if latest is None else max(latest, mtime)

    update(path)
    if path.is_dir():
        for dirpath, dirnames, filenames in os.walk(path, onerror=lambda _exc: None):
            for name in dirnames + filenames:
                update(Path(dirpath) / name)
    return latest


def format_mtime_utc(mtime: float | None) -> str:
    if mtime is None:
        return ""
    return datetime.fromtimestamp(mtime, timezone.utc).isoformat(timespec="seconds")


def mtime_age_minutes(mtime: float | None, observed_at: datetime) -> float | None:
    if mtime is None:
        return None
    return round(max(0.0, observed_at.timestamp() - mtime) / 60.0, 1)


def is_placeholder(value: str) -> bool:
    normalized = value.strip().upper()
    if not normalized or normalized in {"NA", "N/A", "TBD", "UNKNOWN"}:
        return True
    placeholder_tokens = ("TBD", "REVIEW_REQUIRED", "BEFORE USE", "BEFORE WORKSPACE USE", "UNKNOWN")
    return any(token in normalized for token in placeholder_tokens)


def review_documentation_state(row: dict[str, str] | None) -> str:
    if not row:
        return "MISSING_REVIEW_RECORD"
    status = row.get("review_status", "").strip()
    if status == "PROMOTED_TO_SHARED_MANIFEST":
        return "PROMOTED_TO_SHARED_MANIFEST"
    if any(is_placeholder(row.get(field, "")) for field in REVIEW_DETAIL_COLUMNS):
        return "OPEN_REVIEW_GATE"
    return "DOCUMENTED_REVIEW_RECORD"


def read_unregistered_review(path: Path) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    issues: list[dict[str, str]] = []
    if not path.exists():
        return [], []
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        missing = sorted(REQUIRED_REVIEW_COLUMNS - set(reader.fieldnames or []))
        if missing:
            issues.append(
                {
                    "severity": "ERROR",
                    "database_id": str(path),
                    "code": "unregistered_review_missing_columns",
                    "message": "missing required columns: " + ", ".join(missing),
                }
            )
        rows = [dict(row) for row in reader]
    seen: set[str] = set()
    for row in rows:
        storage_path = row.get("storage_path", "").strip()
        status = row.get("review_status", "").strip()
        asset_id = row.get("asset_name", storage_path)
        if not storage_path:
            issues.append(
                {
                    "severity": "ERROR",
                    "database_id": asset_id,
                    "code": "unregistered_review_missing_storage_path",
                    "message": "storage_path is required in unregistered storage review queue",
                }
            )
            continue
        if storage_path in seen:
            issues.append(
                {
                    "severity": "ERROR",
                    "database_id": asset_id,
                    "code": "unregistered_review_duplicate_storage_path",
                    "message": f"duplicate storage_path in unregistered storage review queue: {storage_path}",
                }
            )
        seen.add(storage_path)
        if status not in ALLOWED_REVIEW_STATUSES:
            issues.append(
                {
                    "severity": "ERROR",
                    "database_id": asset_id,
                    "code": "unregistered_review_invalid_status",
                    "message": f"review_status must be one of {sorted(ALLOWED_REVIEW_STATUSES)}; got {status}",
                }
            )
        candidate = Path(storage_path)
        if not candidate.exists() and not candidate.is_symlink() and status != "PROMOTED_TO_SHARED_MANIFEST":
            issues.append(
                {
                    "severity": "WARN",
                    "database_id": asset_id,
                    "code": "unregistered_review_path_missing",
                    "message": f"review queue path does not currently exist: {storage_path}",
                }
            )
    return rows, issues


def read_manifest(path: Path) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    issues: list[dict[str, str]] = []
    if not path.exists():
        return [], [{"severity": "ERROR", "database_id": "", "code": "missing_manifest", "message": f"missing manifest: {path}"}]
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        missing = sorted(REQUIRED_COLUMNS - set(reader.fieldnames or []))
        if missing:
            issues.append(
                {
                    "severity": "ERROR",
                    "database_id": "",
                    "code": "missing_columns",
                    "message": "missing required columns: " + ", ".join(missing),
                }
            )
        rows = [dict(row) for row in reader]
    return rows, issues


def load_json_status(path: Path | None) -> str:
    if not path or not path.exists() or path.suffix != ".json":
        return ""
    try:
        return str(json.loads(path.read_text()).get("status", ""))
    except (OSError, json.JSONDecodeError):
        return ""


def audit_manifest_rows(rows: list[dict[str, str]], storage_root: Path) -> tuple[list[dict[str, object]], list[dict[str, str]], list[dict[str, object]]]:
    records: list[dict[str, object]] = []
    issues: list[dict[str, str]] = []
    cleanup_candidates: list[dict[str, object]] = []
    seen: set[str] = set()

    def issue(severity: str, row: dict[str, str], code: str, message: str) -> None:
        issues.append({"severity": severity, "database_id": row.get("database_id", ""), "code": code, "message": message})

    for row in rows:
        database_id = row.get("database_id", "")
        if not database_id:
            issue("ERROR", row, "missing_database_id", "database_id is required")
        elif database_id in seen:
            issue("ERROR", row, "duplicate_database_id", f"duplicate database_id: {database_id}")
        seen.add(database_id)

        for field in (
            "biological_reason",
            "input_required",
            "interpreted_output",
            "expected_disk_gb",
            "source_url",
            "license_or_reuse",
            "limitation",
            "next_action",
        ):
            if not row.get(field):
                issue("ERROR", row, f"missing_{field}", f"{field} is required")

        current = path_or_none(row.get("current_path", ""))
        target = path_or_none(row.get("target_path", ""))
        provenance = path_or_none(row.get("provenance", ""))
        status = row.get("status", "")
        is_deferred = status.startswith(DEFERRED_STATUS_PREFIXES) or "NOT_INSTALLED" in status
        source_provenance_class = classify_source_provenance(row, is_deferred)
        reuse_terms_class = classify_reuse_terms(row, is_deferred)

        current_exists = bool(current and current.exists())
        target_exists = bool(target and target.exists())
        current_is_symlink = bool(current and current.is_symlink())
        current_realpath = str(current.resolve()) if current and (current.exists() or current.is_symlink()) else ""
        target_realpath = str(target.resolve()) if target and target.exists() else ""
        current_points_to_target = bool(current_is_symlink and target_realpath and current_realpath == target_realpath)
        provenance_status = load_json_status(provenance)

        if target and not str(target).startswith(str(storage_root)):
            issue("WARN", row, "target_outside_storage_root", f"target_path is outside storage root: {target}")
        if not is_deferred and target and not target_exists:
            issue("WARN", row, "target_missing", f"target path does not exist yet: {target}")
        if row.get("current_path") not in {"NA", "TBD", ""} and current and not current.exists() and not current.is_symlink():
            issue("WARN", row, "current_missing", f"current path does not exist: {current}")
        if current_is_symlink and "/work/" in current_realpath:
            issue("WARN", row, "unstable_work_symlink", f"current path resolves into volatile work cache: {current_realpath}")
            cleanup_candidates.append(
                {
                    "candidate_id": f"{database_id}:promote_unstable_symlink",
                    "candidate_type": "database_stability",
                    "path": str(current),
                    "size_gb": format_gb(du_bytes(current)),
                    "recommended_action": "promote or redownload database into /mnt/storage/db before production use",
                    "requires_approval": False,
                    "risk": "current symlink breaks if work cache is cleaned",
                }
            )
        if "COPIED_TO_STORAGE_VERIFIED" in status and provenance_status and provenance_status != "PASS":
            issue("ERROR", row, "verification_not_pass", f"provenance status is {provenance_status}, expected PASS")
        if "COPIED_TO_STORAGE_VERIFIED" in status and "WORKSPACE_COPY_RETAINED" in status and current_points_to_target:
            issue("WARN", row, "status_says_copy_retained_but_symlink", f"current path is already a symlink to target: {current}")
        if "COPIED_TO_STORAGE_VERIFIED" in status and current_exists and target_exists and not current_points_to_target:
            cleanup_candidates.append(
                {
                    "candidate_id": f"{database_id}:duplicate_workspace_copy",
                    "candidate_type": "duplicate_database",
                    "path": str(current),
                    "size_gb": format_gb(du_bytes(current)),
                    "recommended_action": "after explicit approval, replace workspace copy with symlink to storage or remove duplicate copy",
                    "requires_approval": True,
                    "risk": "existing commands may reference workspace path unless sheets/symlinks are updated",
                }
            )

        records.append(
            {
                "database_id": database_id,
                "route": row.get("route", ""),
                "status": status,
                "biological_reason": row.get("biological_reason", ""),
                "input_required": row.get("input_required", ""),
                "interpreted_output": row.get("interpreted_output", ""),
                "version_or_build": row.get("version_or_build", ""),
                "expected_disk_gb": row.get("expected_disk_gb", ""),
                "source_url": row.get("source_url", ""),
                "source_provenance_class": source_provenance_class,
                "license_or_reuse": row.get("license_or_reuse", ""),
                "reuse_terms_class": reuse_terms_class,
                "limitation": row.get("limitation", ""),
                "current_path": row.get("current_path", ""),
                "current_exists": current_exists,
                "current_is_symlink": current_is_symlink,
                "current_realpath": current_realpath,
                "current_points_to_target": current_points_to_target,
                "current_size_gb": format_gb(du_bytes(current)) if current else None,
                "target_path": row.get("target_path", ""),
                "target_exists": target_exists,
                "target_realpath": target_realpath,
                "target_size_gb": format_gb(du_bytes(target)) if target else None,
                "provenance": row.get("provenance", ""),
                "provenance_status": provenance_status,
                "next_action": row.get("next_action", ""),
            }
        )

    return records, issues, cleanup_candidates


def audit_unregistered_storage_assets(
    storage_root: Path,
    manifest_records: list[dict[str, object]],
    recent_minutes: float,
    review_records: list[dict[str, str]],
    process_records: list[dict[str, object]],
) -> list[dict[str, object]]:
    if not storage_root.exists() or not storage_root.is_dir():
        return []
    observed_at = datetime.now(timezone.utc)
    review_by_path = {row.get("storage_path", "").strip(): row for row in review_records if row.get("storage_path", "").strip()}

    def candidate_process_matches(candidate: Path) -> list[dict[str, object]]:
        storage_text = str(candidate)
        asset_name = candidate.name.lower()
        storage_root_text = str(storage_root)
        matches: list[dict[str, object]] = []
        for process in process_records:
            command = str(process.get("command", ""))
            command_lower = command.lower()
            if storage_text in command or (asset_name in command_lower and storage_root_text in command):
                matches.append(process)
        return matches

    registered_paths: set[Path] = set()
    for row in manifest_records:
        for field in ("target_path", "current_path"):
            value = str(row.get(field, "")).strip()
            candidate = path_or_none(value)
            if candidate is None:
                continue
            try:
                candidate.relative_to(storage_root)
            except ValueError:
                continue
            registered_paths.add(candidate)

    def related_to_registered(candidate: Path) -> bool:
        for registered in registered_paths:
            try:
                candidate.relative_to(registered)
                return True
            except ValueError:
                pass
            try:
                registered.relative_to(candidate)
                return True
            except ValueError:
                pass
        return False

    def make_record(candidate: Path) -> dict[str, object]:
        latest_mtime = latest_file_mtime(candidate)
        age_minutes = mtime_age_minutes(latest_mtime, observed_at)
        review_row = review_by_path.get(str(candidate))
        review_state = review_documentation_state(review_row)
        review_queue_status = review_row.get("review_status", "").strip() if review_row else ""
        review_queue_next_action = review_row.get("next_action", "").strip() if review_row else ""
        recently_modified = bool(age_minutes is not None and age_minutes <= recent_minutes)
        active_process_matches = candidate_process_matches(candidate)
        active_process_count = len(active_process_matches)
        active_process_evidence = "; ".join(
            f"pid={row.get('pid')} elapsed={row.get('elapsed')} cmd={row.get('command')}"
            for row in active_process_matches[:5]
        )
        if not review_row:
            review_status = "MISSING_REVIEW_RECORD"
            recommended_action = (
                "identify owner, biological purpose, source URL, version/build, checksum, reuse terms, "
                "and limitation; add to shared database manifest only if this workspace should manage it"
            )
        elif review_state == "OPEN_REVIEW_GATE":
            review_status = "REVIEW_REQUIRED"
            recommended_action = (
                "complete the unregistered-storage review queue fields before use, cleanup, or manifest promotion"
            )
        elif review_queue_status in {"DOCUMENTED_EXTERNAL_DO_NOT_USE", "IGNORE_EXTERNAL_ASSET", "CANDIDATE_FOR_SHARED_MANIFEST", "BLOCKED"}:
            review_status = review_queue_status
            recommended_action = review_queue_next_action or "follow the documented unregistered-storage review queue action"
        elif review_queue_status == "PROMOTED_TO_SHARED_MANIFEST":
            review_status = "PROMOTED_TO_SHARED_MANIFEST_RECHECK"
            recommended_action = (
                "review why this path is still detected as unregistered; update the shared manifest or review queue if needed"
            )
        else:
            review_status = "REVIEW_REQUIRED"
            recommended_action = (
                "identify owner, biological purpose, source URL, version/build, checksum, reuse terms, "
                "and limitation; add to shared database manifest only if this workspace should manage it"
            )
        if recently_modified:
            review_status = "RECENTLY_MODIFIED_REVIEW_REQUIRED"
        if active_process_count:
            review_status = "ACTIVE_PROCESS_REVIEW_REQUIRED"
        blocked_action = "do not use for analysis, delete, or classify as verified until documented"
        if recently_modified:
            blocked_action = (
                "do not use for analysis, delete, or classify as verified; asset was modified within "
                "the recent-storage window and may still be staging or externally changing"
            )
        if active_process_count:
            blocked_action = (
                "do not use for analysis, delete, or classify as verified; active process evidence indicates "
                "this asset may still be staging or externally changing"
            )
        return {
            "asset_name": candidate.name,
            "storage_path": str(candidate),
            "asset_type": "unregistered_storage_root",
            "size_gb": format_gb(du_bytes(candidate)),
            "latest_modified_utc": format_mtime_utc(latest_mtime),
            "age_minutes": age_minutes,
            "recent_threshold_minutes": recent_minutes,
            "recently_modified": recently_modified,
            "active_process_count": active_process_count,
            "active_process_evidence": active_process_evidence,
            "review_queue_recorded": bool(review_row),
            "review_queue_status": review_queue_status,
            "review_queue_intended_action": review_row.get("intended_action", "") if review_row else "",
            "review_queue_documentation_state": review_state,
            "review_queue_next_action": review_queue_next_action,
            "registered_in_manifest": False,
            "review_status": review_status,
            "recommended_action": recommended_action,
            "blocked_action": blocked_action,
        }

    records: list[dict[str, object]] = []
    seen: set[str] = set()
    for child in sorted(storage_root.iterdir()):
        if child.name.startswith(".") or (not child.is_dir() and not child.is_symlink()):
            continue
        if child.name in IGNORED_STORAGE_ROOT_NAMES:
            continue
        if not related_to_registered(child):
            records.append(make_record(child))
            seen.add(str(child))
            continue
        if not child.is_dir():
            continue
        for grandchild in sorted(child.iterdir()):
            if grandchild.name.startswith(".") or (not grandchild.is_dir() and not grandchild.is_symlink()):
                continue
            if related_to_registered(grandchild):
                continue
            key = str(grandchild)
            if key in seen:
                continue
            records.append(make_record(grandchild))
            seen.add(key)
    return records


def audit_database_sheets(root: Path) -> tuple[list[dict[str, object]], list[dict[str, str]]]:
    sheet_records: list[dict[str, object]] = []
    issues: list[dict[str, str]] = []
    for sheet in sorted((root / "03_databases").rglob("*databases.csv")):
        try:
            with sheet.open(newline="") as handle:
                reader = csv.DictReader(handle)
                rows = [dict(row) for row in reader]
        except OSError as exc:
            issues.append({"severity": "ERROR", "database_id": str(sheet), "code": "sheet_read_error", "message": str(exc)})
            continue
        for index, row in enumerate(rows, start=2):
            db_path = Path(row.get("db_path", ""))
            exists = db_path.exists()
            if not exists:
                issues.append(
                    {
                        "severity": "ERROR",
                        "database_id": str(sheet),
                        "code": "sheet_db_path_missing",
                        "message": f"line {index} db_path does not exist: {db_path}",
                    }
                )
            sheet_records.append(
                {
                    "sheet": str(sheet),
                    "line": index,
                    "tool": row.get("tool", ""),
                    "db_name": row.get("db_name", ""),
                    "db_path": str(db_path),
                    "db_path_exists": exists,
                    "db_path_size_gb": format_gb(du_bytes(db_path)) if exists else None,
                }
            )
    return sheet_records, issues


def write_tsv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    fields = list(rows[0].keys())
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(path: Path, result: dict[str, object]) -> None:
    summary = result["summary"]
    lines = [
        "# Shared Database Audit",
        "",
        f"Status: `{summary['status']}`",
        "",
        f"Generated: `{summary['timestamp_utc']}`",
        "",
        "## Summary",
        "",
        f"- Manifest rows: `{summary['manifest_records']}`",
        f"- Database sheets audited: `{summary['database_sheets']}`",
        f"- Sheet rows audited: `{summary['database_sheet_rows']}`",
        f"- Source provenance classes: `{summary['source_provenance_class_counts']}`",
        f"- Reuse/terms classes: `{summary['reuse_terms_class_counts']}`",
        f"- Unregistered storage assets: `{summary['unregistered_storage_asset_count']}` / `{summary['unregistered_storage_asset_size_gb']}` GB",
        f"- Recently modified unregistered storage assets: `{summary['unregistered_storage_recent_asset_count']}` within `{summary['unregistered_storage_recent_threshold_minutes']}` minutes",
        f"- Active storage-referencing processes: `{summary['shared_storage_active_process_count']}` total; `{summary['unregistered_storage_active_process_asset_count']}` unregistered assets affected",
        f"- Unregistered storage review queue: `{summary['unregistered_storage_review_record_count']}` records; `{summary['unregistered_storage_review_open_gate_count']}` open gates; `{summary['unregistered_storage_review_missing_record_count']}` missing review records",
        f"- Errors: `{summary['error_count']}`",
        f"- Warnings: `{summary['warning_count']}`",
        f"- Cleanup candidates: `{summary['cleanup_candidate_count']}`",
        "",
        "## Source Provenance Classes",
        "",
        "These classes make the source/reuse state scannable without changing pass/fail status. `REMOTE_SOURCE_RECORDED` means an installed database has an explicit remote source URL; `LOCAL_SOURCE_BUNDLE_ONLY` means a local bundle is preserved but the original remote URL is not recorded; `DEFERRED_SOURCE_GATE` marks intentional not-installed decisions that still need source review before download; `DEFERRED_SOURCE_CANDIDATE_RECORDED` means an official planning source has been recorded, but exact release, size, checksum, terms, and project justification are still required before staging.",
        "",
    ]
    for row in result.get("manifest_records", []):
        lines.append(
            f"- `{row['database_id']}`: source `{row.get('source_provenance_class', '')}`, reuse `{row.get('reuse_terms_class', '')}`"
        )
    lines.extend([
        "",
        "## Unregistered Storage Assets",
        "",
        "These directories are present under the shared storage root but are not represented by concrete manifest records. They are review evidence only: do not use, delete, or call them verified until source, version/build, checksum, reuse terms, biological reason, owner, and limitations are documented.",
        f"Review queue: `{summary['unregistered_storage_review_manifest']}`. Queue rows are triage/provenance records, not verification or approval to use the asset.",
        "",
    ])
    unregistered = result.get("unregistered_storage_assets", [])
    if unregistered:
        for row in unregistered:
            recommended_action = str(row.get("recommended_action", "")).rstrip(".")
            lines.append(
                f"- `{row.get('asset_name', '')}` `{row.get('storage_path', '')}` "
                f"({row.get('size_gb')} GB; latest modified `{row.get('latest_modified_utc', '')}`; "
                f"recently modified `{row.get('recently_modified', '')}`; "
                f"active processes `{row.get('active_process_count', 0)}`; "
                f"review status `{row.get('review_status', '')}`; "
                f"review queue `{row.get('review_queue_documentation_state', '')}`): {recommended_action}."
            )
    else:
        lines.append("No unregistered storage asset roots found.")
    lines.extend([
        "",
        "## Key Findings",
        "",
    ])
    if result["issues"]:
        for issue in result["issues"]:
            lines.append(f"- `{issue['severity']}` `{issue['code']}` {issue['database_id']}: {issue['message']}")
    else:
        lines.append("No issues found.")
    lines.extend(["", "## Cleanup Candidates", ""])
    if result["cleanup_candidates"]:
        for row in result["cleanup_candidates"]:
            lines.append(
                f"- `{row['candidate_type']}` `{row['path']}` ({row.get('size_gb')} GB): {row['recommended_action']}. Approval required: `{row['requires_approval']}`."
            )
    else:
        lines.append("No cleanup candidates found.")
    lines.extend(
        [
            "",
            "## Report Files",
            "",
            f"- JSON: `{result['outputs']['json']}`",
            f"- Manifest records TSV: `{result['outputs']['manifest_records']}`",
            f"- Database sheet records TSV: `{result['outputs']['database_sheet_records']}`",
            f"- Unregistered storage assets TSV: `{result['outputs']['unregistered_storage_assets']}`",
            f"- Unregistered storage review queue: `{result['outputs']['unregistered_storage_review']}`",
            f"- Active storage processes TSV: `{result['outputs']['active_storage_processes']}`",
            f"- Cleanup candidates TSV: `{result['outputs']['cleanup_candidates']}`",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def main() -> int:
    args = parse_args()
    rows, issues = read_manifest(args.manifest)
    manifest_records, manifest_issues, cleanup_candidates = audit_manifest_rows(rows, args.storage_root)
    review_records, review_issues = read_unregistered_review(args.unregistered_review)
    active_process_records = active_storage_processes(args.storage_root)
    unregistered_storage_assets = audit_unregistered_storage_assets(
        args.storage_root,
        manifest_records,
        args.recent_storage_minutes,
        review_records,
        active_process_records,
    )
    sheet_records, sheet_issues = audit_database_sheets(ROOT)
    issues.extend(manifest_issues)
    issues.extend(review_issues)
    issues.extend(sheet_issues)
    if unregistered_storage_assets:
        total_unregistered_gb = round(sum(format_gb(du_bytes(Path(str(row["storage_path"])))) or 0.0 for row in unregistered_storage_assets), 3)
        issues.append(
            {
                "severity": "WARN",
                "database_id": "storage_root",
                "code": "unregistered_storage_assets_present",
                "message": (
                    f"{len(unregistered_storage_assets)} storage root(s) under {args.storage_root} are not represented "
                    f"by concrete shared-database manifest records; listed size {total_unregistered_gb} GB"
                ),
            }
        )
    current_unregistered_paths = {str(row.get("storage_path", "")) for row in unregistered_storage_assets}
    reviewed_paths = {row.get("storage_path", "").strip() for row in review_records if row.get("storage_path", "").strip()}
    missing_review_records = [row for row in unregistered_storage_assets if not row.get("review_queue_recorded")]
    open_review_records = [
        row
        for row in unregistered_storage_assets
        if row.get("review_queue_documentation_state") in {"MISSING_REVIEW_RECORD", "OPEN_REVIEW_GATE"}
    ]
    documented_review_records = [
        row for row in unregistered_storage_assets if row.get("review_queue_documentation_state") == "DOCUMENTED_REVIEW_RECORD"
    ]
    stale_review_paths = sorted(reviewed_paths - current_unregistered_paths)
    if missing_review_records:
        names = ", ".join(str(row.get("asset_name", "")) for row in missing_review_records)
        issues.append(
            {
                "severity": "WARN",
                "database_id": "storage_root",
                "code": "unregistered_storage_assets_missing_review_records",
                "message": f"{len(missing_review_records)} unregistered storage root(s) lack review-queue rows: {names}",
            }
        )
    if open_review_records:
        names = ", ".join(str(row.get("asset_name", "")) for row in open_review_records)
        issues.append(
            {
                "severity": "WARN",
                "database_id": "storage_root",
                "code": "unregistered_storage_review_open_gates",
                "message": f"{len(open_review_records)} unregistered storage root(s) still need source/version/checksum/reuse/purpose review: {names}",
            }
        )
    if stale_review_paths:
        issues.append(
            {
                "severity": "WARN",
                "database_id": "storage_root",
                "code": "unregistered_storage_review_paths_not_current",
                "message": "review queue contains paths not currently detected as unregistered storage roots: " + ", ".join(stale_review_paths),
            }
        )
    active_process_assets = [row for row in unregistered_storage_assets if int(row.get("active_process_count") or 0) > 0]
    if active_process_assets:
        names = ", ".join(str(row.get("asset_name", "")) for row in active_process_assets)
        issues.append(
            {
                "severity": "WARN",
                "database_id": "storage_root",
                "code": "unregistered_storage_assets_active_processes",
                "message": f"{len(active_process_assets)} unregistered storage root(s) have active process evidence: {names}",
            }
        )
    recently_modified_unregistered = [row for row in unregistered_storage_assets if row.get("recently_modified")]
    if recently_modified_unregistered:
        names = ", ".join(str(row.get("asset_name", "")) for row in recently_modified_unregistered)
        issues.append(
            {
                "severity": "WARN",
                "database_id": "storage_root",
                "code": "unregistered_storage_assets_recently_modified",
                "message": (
                    f"{len(recently_modified_unregistered)} unregistered storage root(s) were modified within "
                    f"{args.recent_storage_minutes} minutes: {names}; treat them as possibly incomplete until documented"
                ),
            }
        )
    errors = sum(1 for issue in issues if issue["severity"] == "ERROR")
    warnings = sum(1 for issue in issues if issue["severity"] == "WARN")
    sheet_count = len({row["sheet"] for row in sheet_records})
    unregistered_storage_asset_size_gb = round(sum(float(row.get("size_gb") or 0.0) for row in unregistered_storage_assets), 3)

    outputs = {
        "json": str(args.outdir / "shared_database_audit.json"),
        "markdown": str(args.outdir / "shared_database_audit.md"),
        "manifest_records": str(args.outdir / "shared_database_audit_manifest_records.tsv"),
        "database_sheet_records": str(args.outdir / "shared_database_audit_database_sheets.tsv"),
        "unregistered_storage_assets": str(args.outdir / "shared_database_unregistered_storage_assets.tsv"),
        "unregistered_storage_review": str(args.unregistered_review),
        "active_storage_processes": str(args.outdir / "shared_database_active_storage_processes.tsv"),
        "cleanup_candidates": str(args.outdir / "shared_database_cleanup_candidates.tsv"),
    }
    result = {
        "summary": {
            "status": "FAIL" if errors else "PASS_WITH_LIMITATIONS" if warnings else "PASS",
            "timestamp_utc": now_utc(),
            "manifest": str(args.manifest),
            "storage_root": str(args.storage_root),
            "manifest_records": len(rows),
            "database_sheets": sheet_count,
            "database_sheet_rows": len(sheet_records),
            "source_provenance_class_counts": count_values(manifest_records, "source_provenance_class"),
            "reuse_terms_class_counts": count_values(manifest_records, "reuse_terms_class"),
            "unregistered_storage_asset_count": len(unregistered_storage_assets),
            "unregistered_storage_asset_size_gb": unregistered_storage_asset_size_gb,
            "unregistered_storage_asset_note": "present under storage root but not represented by concrete manifest records; review and document before use or cleanup",
            "unregistered_storage_recent_threshold_minutes": args.recent_storage_minutes,
            "unregistered_storage_recent_asset_count": len(recently_modified_unregistered),
            "unregistered_storage_recent_asset_names": ", ".join(
                str(row.get("asset_name", "")) for row in recently_modified_unregistered
            ),
            "shared_storage_active_process_count": len(active_process_records),
            "unregistered_storage_active_process_asset_count": len(active_process_assets),
            "unregistered_storage_active_process_asset_names": ", ".join(
                str(row.get("asset_name", "")) for row in active_process_assets
            ),
            "unregistered_storage_active_process_note": "active process evidence is read-only ps output and indicates possible external staging; it is not verification or approval to use the asset",
            "unregistered_storage_review_manifest": str(args.unregistered_review),
            "unregistered_storage_review_record_count": len(review_records),
            "unregistered_storage_review_missing_record_count": len(missing_review_records),
            "unregistered_storage_review_open_gate_count": len(open_review_records),
            "unregistered_storage_review_documented_count": len(documented_review_records),
            "unregistered_storage_review_note": "review queue records triage/provenance state only; assets remain unverified until promoted to the shared database manifest with source/version/checksum/reuse/purpose evidence",
            "error_count": errors,
            "warning_count": warnings,
            "cleanup_candidate_count": len(cleanup_candidates),
        },
        "issues": issues,
        "manifest_records": manifest_records,
        "database_sheet_records": sheet_records,
        "unregistered_storage_assets": unregistered_storage_assets,
        "active_storage_processes": active_process_records,
        "cleanup_candidates": cleanup_candidates,
        "outputs": outputs,
    }
    if not args.no_write:
        args.outdir.mkdir(parents=True, exist_ok=True)
        Path(outputs["json"]).write_text(json.dumps(result, indent=2) + "\n")
        write_markdown(Path(outputs["markdown"]), result)
        write_tsv(Path(outputs["manifest_records"]), manifest_records)
        write_tsv(Path(outputs["database_sheet_records"]), sheet_records)
        write_tsv(Path(outputs["unregistered_storage_assets"]), unregistered_storage_assets)
        write_tsv(Path(outputs["active_storage_processes"]), active_process_records)
        write_tsv(Path(outputs["cleanup_candidates"]), cleanup_candidates)
    if args.json:
        print(json.dumps({"summary": result["summary"], "issues": issues}, indent=2))
    else:
        print(f"Status: {result['summary']['status']}")
        print(f"Errors: {errors}")
        print(f"Warnings: {warnings}")
        if not args.no_write:
            print(f"Report: {outputs['markdown']}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

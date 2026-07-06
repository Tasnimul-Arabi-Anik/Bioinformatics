#!/usr/bin/env python3
"""Plan approval-gated replacement of duplicate workspace databases with symlinks."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "01_metadata" / "_shared_databases" / "shared_database_relocation_manifest.tsv"
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_consolidation"
DEFAULT_COMMAND_DIR = ROOT / "06_runs" / "_workspace_consolidation" / "database_cleanup"
DEFAULT_STORAGE_ROOT = Path("/mnt/storage/db")
DEFAULT_BACKUP_ROOT = Path("/mnt/storage/db/_workspace_backups/metagenome")
READY_STATUS = "COPIED_TO_STORAGE_VERIFIED_WORKSPACE_COPY_RETAINED"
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create a non-destructive approval packet for replacing verified duplicate "
            "workspace database copies with symlinks to /mnt/storage/db."
        )
    )
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Shared database relocation manifest TSV.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--command-dir", type=Path, default=DEFAULT_COMMAND_DIR, help="Directory for generated command stubs.")
    parser.add_argument("--storage-root", type=Path, default=DEFAULT_STORAGE_ROOT, help="Shared storage root.")
    parser.add_argument("--backup-root", type=Path, default=DEFAULT_BACKUP_ROOT, help="Storage backup root used by generated commands.")
    parser.add_argument("--candidate-id", action="append", default=[], help="Limit planning to one database_id. May be repeated.")
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    parser.add_argument("--no-write", action="store_true", help="Run checks without writing reports or command stubs.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def path_or_none(value: str) -> Path | None:
    if not value or value in {"NA", "TBD"} or "<" in value or ">" in value:
        return None
    return Path(value)


def du_bytes(path: Path) -> int | None:
    if not path.exists() and not path.is_symlink():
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


def read_manifest(path: Path) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    if not path.exists():
        return [], [{"severity": "ERROR", "database_id": "", "code": "missing_manifest", "message": f"missing manifest: {path}"}]
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        missing = sorted(REQUIRED_COLUMNS - set(reader.fieldnames or []))
        issues = []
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


def shell_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def safe_id(value: str) -> str:
    return "".join(char if char.isalnum() or char in {"_", "-", "."} else "_" for char in value)


def plan_rows(
    manifest_rows: list[dict[str, str]],
    selected_ids: set[str],
    storage_root: Path,
    backup_root: Path,
) -> tuple[list[dict[str, object]], list[dict[str, str]]]:
    rows: list[dict[str, object]] = []
    issues: list[dict[str, str]] = []
    for row in manifest_rows:
        database_id = row.get("database_id", "")
        if selected_ids and database_id not in selected_ids:
            continue
        if row.get("status") != READY_STATUS and not selected_ids:
            continue
        current = path_or_none(row.get("current_path", ""))
        target = path_or_none(row.get("target_path", ""))
        provenance = path_or_none(row.get("provenance", ""))
        issue_messages: list[str] = []
        if row.get("status") != READY_STATUS:
            issue_messages.append(f"status is {row.get('status', '')}, expected {READY_STATUS}")
        if not current:
            issue_messages.append("current_path is not concrete")
        if not target:
            issue_messages.append("target_path is not concrete")
        current_exists = bool(current and (current.exists() or current.is_symlink()))
        current_is_symlink = bool(current and current.is_symlink())
        target_exists = bool(target and target.exists())
        target_under_storage = bool(target and str(target).startswith(str(storage_root)))
        provenance_status = load_json_status(provenance)
        if current and not current_exists:
            issue_messages.append(f"current path missing: {current}")
        if current_is_symlink:
            issue_messages.append(f"current path is already a symlink: {current}")
        if target and not target_exists:
            issue_messages.append(f"target path missing: {target}")
        if target and not target_under_storage:
            issue_messages.append(f"target path is outside storage root: {target}")
        if provenance and provenance_status and provenance_status != "PASS":
            issue_messages.append(f"provenance status is {provenance_status}, expected PASS")

        candidate_id = f"{database_id}:replace_workspace_copy_with_storage_symlink"
        planned_backup = backup_root / "${METAGENOME_DB_CLEANUP_TIMESTAMP}" / safe_id(database_id)
        status = "READY_FOR_EXPLICIT_APPROVAL" if not issue_messages else "BLOCKED_NEEDS_REVIEW"
        if status != "READY_FOR_EXPLICIT_APPROVAL":
            issues.append(
                {
                    "severity": "WARN",
                    "database_id": database_id,
                    "code": "candidate_not_ready",
                    "message": "; ".join(issue_messages),
                }
            )
        rows.append(
            {
                "candidate_id": candidate_id,
                "database_id": database_id,
                "route": row.get("route", ""),
                "status": status,
                "current_path": str(current) if current else "",
                "target_path": str(target) if target else "",
                "planned_storage_backup_path": str(planned_backup),
                "current_exists": current_exists,
                "current_is_symlink": current_is_symlink,
                "target_exists": target_exists,
                "target_under_storage_root": target_under_storage,
                "provenance": row.get("provenance", ""),
                "provenance_status": provenance_status,
                "workspace_size_gb": format_gb(du_bytes(current)) if current else None,
                "approval_required": True,
                "planned_action": "move workspace copy to storage backup root, create symlink at original workspace path, rerun full workspace state refresh",
                "risk": "commands remain path-stable via symlink, but rollback needs the storage backup path",
                "blockers": "; ".join(issue_messages),
            }
        )
    return rows, issues


def write_tsv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        path.write_text("")
        return
    fields = list(rows[0].keys())
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_execute_script(path: Path, rows: list[dict[str, object]], backup_root: Path) -> None:
    ready = [row for row in rows if row["status"] == "READY_FOR_EXPLICIT_APPROVAL"]
    lines = [
        "#!/usr/bin/env bash",
        "set -euo pipefail",
        "",
        "if [[ \"${METAGENOME_APPROVED_DB_SYMLINK_CLEANUP:-}\" != \"yes\" ]]; then",
        "  echo \"Refusing to run. Set METAGENOME_APPROVED_DB_SYMLINK_CLEANUP=yes only after explicit user approval.\" >&2",
        "  exit 2",
        "fi",
        "",
        "METAGENOME_DB_CLEANUP_TIMESTAMP=\"${METAGENOME_DB_CLEANUP_TIMESTAMP:-$(date -u +%Y%m%dT%H%M%SZ)}\"",
        f"BACKUP_ROOT=\"${{METAGENOME_DB_BACKUP_ROOT:-{backup_root}/{ '${METAGENOME_DB_CLEANUP_TIMESTAMP}' }}}\"",
        "mkdir -p \"$BACKUP_ROOT\"",
        "echo \"Backup root: $BACKUP_ROOT\"",
        "",
        "convert_database() {",
        "  local candidate_id=\"$1\"",
        "  local current=\"$2\"",
        "  local target=\"$3\"",
        "  local backup=\"$4\"",
        "  echo \"Converting ${candidate_id}\"",
        "  [[ -d \"$target\" ]] || { echo \"Target missing or not a directory: $target\" >&2; exit 1; }",
        "  [[ -d \"$current\" ]] || { echo \"Current path missing or not a directory: $current\" >&2; exit 1; }",
        "  [[ ! -L \"$current\" ]] || { echo \"Current path is already a symlink: $current\" >&2; exit 1; }",
        "  [[ ! -e \"$backup\" ]] || { echo \"Backup path already exists: $backup\" >&2; exit 1; }",
        "  mkdir -p \"$(dirname \"$backup\")\"",
        "  mv \"$current\" \"$backup\"",
        "  if ! ln -s \"$target\" \"$current\"; then",
        "    echo \"Symlink creation failed; rolling back ${candidate_id}\" >&2",
        "    mv \"$backup\" \"$current\"",
        "    exit 1",
        "  fi",
        "  [[ -e \"$current\" ]] || { echo \"Symlink does not resolve after conversion: $current\" >&2; exit 1; }",
        "  printf '%s\\t%s\\t%s\\t%s\\n' \"$candidate_id\" \"$current\" \"$target\" \"$backup\" >> \"${BACKUP_ROOT}/applied_manifest.tsv\"",
        "}",
        "",
    ]
    if not ready:
        lines.append("echo \"No ready database symlink cleanup candidates.\"")
    for row in ready:
        backup_arg = '"$BACKUP_ROOT/' + safe_id(str(row["database_id"])) + '"'
        lines.append(
            "convert_database "
            + " ".join(
                [
                    shell_quote(str(row["candidate_id"])),
                    shell_quote(str(row["current_path"])),
                    shell_quote(str(row["target_path"])),
                    backup_arg,
                ]
            )
        )
    lines.extend(
        [
            "",
            "echo \"Conversion complete. Rerun the full non-destructive state refresh:\"",
            "echo \"  bash 09_scripts/35_refresh_workspace_state.sh\"",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def write_rollback_script(path: Path, rows: list[dict[str, object]]) -> None:
    ready = [row for row in rows if row["status"] == "READY_FOR_EXPLICIT_APPROVAL"]
    lines = [
        "#!/usr/bin/env bash",
        "set -euo pipefail",
        "",
        "if [[ \"${METAGENOME_APPROVED_DB_SYMLINK_ROLLBACK:-}\" != \"yes\" ]]; then",
        "  echo \"Refusing to run. Set METAGENOME_APPROVED_DB_SYMLINK_ROLLBACK=yes only after explicit user approval.\" >&2",
        "  exit 2",
        "fi",
        ": \"${METAGENOME_DB_BACKUP_ROOT:?Set METAGENOME_DB_BACKUP_ROOT to the backup root printed by the execute script}\"",
        "",
        "rollback_database() {",
        "  local candidate_id=\"$1\"",
        "  local current=\"$2\"",
        "  local backup=\"$3\"",
        "  echo \"Rolling back ${candidate_id}\"",
        "  [[ -L \"$current\" ]] || { echo \"Current path is not a symlink: $current\" >&2; exit 1; }",
        "  [[ -d \"$backup\" ]] || { echo \"Backup path missing or not a directory: $backup\" >&2; exit 1; }",
        "  unlink \"$current\"",
        "  mv \"$backup\" \"$current\"",
        "}",
        "",
    ]
    if not ready:
        lines.append("echo \"No ready database symlink cleanup candidates were planned.\"")
    for row in ready:
        backup_arg = '"$METAGENOME_DB_BACKUP_ROOT/' + safe_id(str(row["database_id"])) + '"'
        lines.append(
            "rollback_database "
            + " ".join(
                [
                    shell_quote(str(row["candidate_id"])),
                    shell_quote(str(row["current_path"])),
                    backup_arg,
                ]
            )
        )
    path.write_text("\n".join(lines) + "\n")


def write_markdown(path: Path, result: dict[str, object]) -> None:
    summary = result["summary"]
    lines = [
        "# Shared Database Symlink Cleanup Plan",
        "",
        f"Status: `{summary['status']}`",
        "",
        f"Generated: `{summary['timestamp_utc']}`",
        "",
        "## Summary",
        "",
        f"- Planned candidates: `{summary['candidate_count']}`",
        f"- Ready for explicit approval: `{summary['ready_count']}`",
        f"- Blocked/review needed: `{summary['blocked_count']}`",
        f"- Potential workspace copy size moved off SSD after execution: `{summary['ready_workspace_size_gb']}` GB",
        f"- Backup root used by generated commands: `{summary['backup_root']}`",
        "",
        "## Safety Position",
        "",
        "This helper did not move, delete, or symlink any database. It only generated an approval packet.",
        "The generated execute script moves each workspace copy into a storage backup directory, then creates a symlink at the original workspace path.",
        "This keeps command paths stable and preserves a rollback copy, but it still requires explicit user approval before execution.",
        "",
        "## Approval-Gated Commands",
        "",
        "After explicit approval, run:",
        "",
        "```bash",
        "METAGENOME_APPROVED_DB_SYMLINK_CLEANUP=yes bash " + result["outputs"]["execute_script"],
        "bash 09_scripts/35_refresh_workspace_state.sh",
        "```",
        "",
        "If rollback is explicitly approved and needed, set `METAGENOME_DB_BACKUP_ROOT` to the backup root printed by the execute script and run:",
        "",
        "```bash",
        "METAGENOME_APPROVED_DB_SYMLINK_ROLLBACK=yes METAGENOME_DB_BACKUP_ROOT=<backup_root> bash " + result["outputs"]["rollback_script"],
        "```",
        "",
        "## Candidates",
        "",
    ]
    if result["plan_rows"]:
        for row in result["plan_rows"]:
            lines.append(
                f"- `{row['status']}` `{row['database_id']}`: `{row['current_path']}` -> `{row['target_path']}` "
                f"({row['workspace_size_gb']} GB). Approval required: `{row['approval_required']}`."
            )
            if row["blockers"]:
                lines.append(f"  Blockers: {row['blockers']}")
    else:
        lines.append("No candidate rows were selected.")
    lines.extend(["", "## Issues", ""])
    if result["issues"]:
        for issue in result["issues"]:
            lines.append(f"- `{issue['severity']}` `{issue['code']}` {issue['database_id']}: {issue['message']}")
    else:
        lines.append("No issues found.")
    lines.extend(
        [
            "",
            "## Report Files",
            "",
            f"- JSON: `{result['outputs']['json']}`",
            f"- Plan TSV: `{result['outputs']['plan_tsv']}`",
            f"- Execute script: `{result['outputs']['execute_script']}`",
            f"- Rollback script: `{result['outputs']['rollback_script']}`",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def main() -> int:
    args = parse_args()
    selected_ids = set(args.candidate_id)
    manifest_rows, issues = read_manifest(args.manifest)
    rows, row_issues = plan_rows(manifest_rows, selected_ids, args.storage_root, args.backup_root)
    issues.extend(row_issues)
    ready = [row for row in rows if row["status"] == "READY_FOR_EXPLICIT_APPROVAL"]
    blocked = [row for row in rows if row["status"] != "READY_FOR_EXPLICIT_APPROVAL"]
    errors = sum(1 for issue in issues if issue["severity"] == "ERROR")
    warnings = sum(1 for issue in issues if issue["severity"] == "WARN")
    status = "FAIL" if errors else "PASS_WITH_LIMITATIONS" if warnings or blocked else "PASS"
    outputs = {
        "json": str(args.outdir / "shared_database_symlink_cleanup_plan.json"),
        "markdown": str(args.outdir / "shared_database_symlink_cleanup_plan.md"),
        "plan_tsv": str(args.outdir / "shared_database_symlink_cleanup_plan.tsv"),
        "execute_script": str(args.command_dir / "shared_database_symlink_cleanup_execute.sh"),
        "rollback_script": str(args.command_dir / "shared_database_symlink_cleanup_rollback.sh"),
    }
    summary = {
        "status": status,
        "timestamp_utc": now_utc(),
        "manifest": str(args.manifest),
        "storage_root": str(args.storage_root),
        "backup_root": str(args.backup_root),
        "candidate_count": len(rows),
        "ready_count": len(ready),
        "blocked_count": len(blocked),
        "ready_workspace_size_gb": round(sum(float(row["workspace_size_gb"] or 0) for row in ready), 3),
        "error_count": errors,
        "warning_count": warnings,
    }
    result = {"summary": summary, "issues": issues, "plan_rows": rows, "outputs": outputs}
    if not args.no_write:
        args.outdir.mkdir(parents=True, exist_ok=True)
        args.command_dir.mkdir(parents=True, exist_ok=True)
        Path(outputs["json"]).write_text(json.dumps(result, indent=2) + "\n")
        write_tsv(Path(outputs["plan_tsv"]), rows)
        write_execute_script(Path(outputs["execute_script"]), rows, args.backup_root)
        write_rollback_script(Path(outputs["rollback_script"]), rows)
        write_markdown(Path(outputs["markdown"]), result)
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

#!/usr/bin/env python3
"""Validate and summarize MAG biological-validation candidates."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "01_metadata" / "_mag_biological_validation" / "mag_candidate_registry.tsv"
DEFAULT_OUTDIR = ROOT / "08_reports" / "mag_biological_validation"
REQUIRED_COLUMNS = {
    "candidate_id",
    "status",
    "priority",
    "category",
    "title",
    "source",
    "source_url",
    "doi",
    "dataset_repository",
    "dataset_id",
    "input_type",
    "route",
    "recommended_workflow",
    "pipeline_version",
    "estimated_download_gb",
    "run_count",
    "truth_set_or_claim",
    "biological_question",
    "expected_outputs",
    "selection_decision",
    "next_action",
    "author_code_status",
    "author_code_url",
    "license_or_reuse",
    "expected_disk_gb",
    "notes",
}
VALID_STATUSES = {
    "RUNNABLE",
    "READY_TO_STAGE",
    "NEEDS_SIZE_AUDIT",
    "NEEDS_METADATA_AUDIT",
    "NEEDS_RAW_READ_URLS",
    "DEFERRED",
    "BLOCKED",
    "PASS",
    "PASS_WITH_LIMITATIONS",
    "FAIL",
}
VALID_CODE_STATUSES = {"CODE_AVAILABLE", "DOC_ONLY", "NO_CODE_FOUND", "LICENSE_BLOCKED", "ACCESS_BLOCKED", "NOT_SCREENED"}
UNKNOWN_SIZE = {"", "unknown", "to_identify", "too_large", "many"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate and summarize MAG biological-validation candidates.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="MAG candidate registry TSV.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Output report directory.")
    parser.add_argument("--max-workspace-gb", type=int, default=500, help="Workspace soft cap in GB.")
    parser.add_argument("--max-added-gb", type=float, default=400.0, help="Added-data target for this MAG goal.")
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    return parser.parse_args()


def workspace_usage_gb(path: Path) -> float:
    total = 0
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [name for name in dirnames if name not in {".git"}]
        for filename in filenames:
            file_path = Path(dirpath) / filename
            try:
                total += file_path.lstat().st_size
            except OSError:
                continue
    return round(total / (1024**3), 3)


def read_registry(path: Path) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    issues: list[dict[str, str]] = []
    if not path.exists():
        return [], [{"severity": "ERROR", "candidate_id": "", "code": "missing_registry", "message": f"missing registry: {path}"}]

    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        missing = sorted(REQUIRED_COLUMNS - set(reader.fieldnames or []))
        if missing:
            issues.append(
                {
                    "severity": "ERROR",
                    "candidate_id": "",
                    "code": "missing_columns",
                    "message": "missing required columns: " + ", ".join(missing),
                }
            )
        rows = [dict(row) for row in reader]
    return rows, issues


def parse_size(value: str) -> float | None:
    normalized = (value or "").strip().lower()
    if normalized in UNKNOWN_SIZE:
        return None
    try:
        return float(normalized)
    except ValueError:
        return None


def validate_rows(rows: list[dict[str, str]], max_added_gb: float) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    seen: set[str] = set()

    def issue(severity: str, row: dict[str, str], code: str, message: str) -> None:
        issues.append({"severity": severity, "candidate_id": row.get("candidate_id", ""), "code": code, "message": message})

    if len(rows) < 5:
        issues.append({"severity": "ERROR", "candidate_id": "", "code": "too_few_candidates", "message": "screen at least five MAG candidates"})

    truth_candidates = [row for row in rows if "truth" in row.get("category", "").lower()]
    real_candidates = [row for row in rows if "real" in row.get("category", "").lower()]
    if not truth_candidates:
        issues.append({"severity": "ERROR", "candidate_id": "", "code": "missing_truth_set_candidate", "message": "at least one truth-set candidate is required"})
    if not real_candidates:
        issues.append({"severity": "WARN", "candidate_id": "", "code": "missing_real_candidate", "message": "no real-paper MAG candidate is recorded"})

    for row in rows:
        cid = row.get("candidate_id", "")
        if not cid:
            issue("ERROR", row, "missing_id", "candidate_id is required")
        elif cid in seen:
            issue("ERROR", row, "duplicate_id", f"duplicate candidate_id: {cid}")
        seen.add(cid)

        if row.get("status") not in VALID_STATUSES:
            issue("ERROR", row, "bad_status", f"status must be one of: {', '.join(sorted(VALID_STATUSES))}")
        if row.get("author_code_status") not in VALID_CODE_STATUSES:
            issue("ERROR", row, "bad_author_code_status", f"author_code_status must be one of: {', '.join(sorted(VALID_CODE_STATUSES))}")
        if row.get("route") != "mag":
            issue("ERROR", row, "bad_route", "MAG biological validation candidates must use route=mag")
        if row.get("recommended_workflow") != "nf-core/mag":
            issue("ERROR", row, "bad_workflow", "recommended_workflow must be nf-core/mag")

        try:
            priority = int(row.get("priority", ""))
            if priority < 1:
                issue("ERROR", row, "bad_priority", "priority must be positive")
        except ValueError:
            issue("ERROR", row, "bad_priority", "priority must be an integer")

        size = parse_size(row.get("estimated_download_gb", ""))
        disk = parse_size(row.get("expected_disk_gb", ""))
        if row.get("status") in {"RUNNABLE", "READY_TO_STAGE"}:
            if size is None:
                issue("ERROR", row, "unknown_runnable_size", "RUNNABLE or READY_TO_STAGE candidates must have numeric estimated_download_gb")
            elif size > max_added_gb:
                issue("ERROR", row, "runnable_over_budget", f"download estimate exceeds {max_added_gb} GB")
            if disk is None:
                issue("WARN", row, "unknown_runnable_disk", "RUNNABLE or READY_TO_STAGE candidates should have numeric expected_disk_gb")
            elif disk > max_added_gb:
                issue("ERROR", row, "runnable_disk_over_budget", f"expected_disk_gb exceeds {max_added_gb} GB")

        if not row.get("truth_set_or_claim") or row.get("truth_set_or_claim") == "to_identify":
            issue("WARN", row, "missing_truth_or_claim", "truth_set_or_claim needs primary-source evidence before execution")
        if row.get("source_url") in {"", "to_identify"}:
            issue("WARN", row, "missing_source_url", "source_url should be identified before execution")
        if row.get("status") in {"PASS", "PASS_WITH_LIMITATIONS"} and not row.get("notes"):
            issue("ERROR", row, "missing_completion_notes", "completed candidates must include notes")

    return issues


def summarize(rows: list[dict[str, str]], issues: list[dict[str, str]], args: argparse.Namespace) -> dict[str, object]:
    status_counts = Counter(row.get("status", "") for row in rows)
    category_counts = Counter(row.get("category", "") for row in rows)
    code_counts = Counter(row.get("author_code_status", "") for row in rows)
    runnable_gb = 0.0
    for row in rows:
        if row.get("status") in {"RUNNABLE", "READY_TO_STAGE"}:
            runnable_gb += parse_size(row.get("estimated_download_gb", "")) or 0.0

    workspace_gb = workspace_usage_gb(ROOT)
    errors = sum(1 for issue in issues if issue["severity"] == "ERROR")
    warnings = sum(1 for issue in issues if issue["severity"] == "WARN")
    if workspace_gb >= args.max_workspace_gb:
        errors += 1
        issues.append(
            {
                "severity": "ERROR",
                "candidate_id": "",
                "code": "workspace_over_cap",
                "message": f"workspace is {workspace_gb} GB, at or above {args.max_workspace_gb} GB",
            }
        )

    next_candidates = [
        row.get("candidate_id", "")
        for row in sorted(rows, key=lambda item: int(item.get("priority", "9999") or 9999))
        if row.get("status") in {"RUNNABLE", "READY_TO_STAGE", "NEEDS_SIZE_AUDIT", "NEEDS_METADATA_AUDIT"}
    ][:3]

    return {
        "status": "FAIL" if errors else "PASS",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "registry": str(args.registry),
        "candidate_records": len(rows),
        "status_counts": dict(status_counts),
        "category_counts": dict(category_counts),
        "author_code_counts": dict(code_counts),
        "runnable_records": status_counts["RUNNABLE"],
        "runnable_download_gb": round(runnable_gb, 3),
        "workspace_gb": workspace_gb,
        "workspace_cap_gb": args.max_workspace_gb,
        "max_added_gb": args.max_added_gb,
        "issue_count": len(issues),
        "error_count": errors,
        "warning_count": warnings,
        "next_candidates": next_candidates,
        "outdir": str(args.outdir),
    }


def write_reports(rows: list[dict[str, str]], issues: list[dict[str, str]], summary: dict[str, object], outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "mag_candidate_registry_summary.json").write_text(
        json.dumps({"summary": summary, "issues": issues, "records": rows}, indent=2) + "\n"
    )

    fields = ["candidate_id", "status", "priority", "category", "dataset_repository", "dataset_id", "estimated_download_gb", "expected_disk_gb", "next_action"]
    with (outdir / "mag_candidate_registry_summary.tsv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        for row in sorted(rows, key=lambda item: int(item.get("priority", "9999") or 9999)):
            writer.writerow({field: row.get(field, "") for field in fields})

    with (outdir / "mag_candidate_registry_summary.md").open("w") as handle:
        handle.write("# MAG Candidate Registry Summary\n\n")
        handle.write(f"Status: `{summary['status']}`\n\n")
        handle.write(f"Candidate records: `{summary['candidate_records']}`\n\n")
        handle.write(f"Workspace size: `{summary['workspace_gb']} GB` of `{summary['workspace_cap_gb']} GB` cap\n\n")
        handle.write(f"Added-data target for this goal: `{summary['max_added_gb']} GB`\n\n")
        handle.write("## Status Counts\n\n")
        for status, count in sorted(summary["status_counts"].items()):
            handle.write(f"- `{status}`: {count}\n")
        handle.write("\n## Next Candidate Gate\n\n")
        if summary["next_candidates"]:
            handle.write("Screen in this order before any download:\n\n")
            for candidate_id in summary["next_candidates"]:
                handle.write(f"- `{candidate_id}`\n")
        else:
            handle.write("No candidate is ready for screening.\n")
        handle.write("\n## Candidate Table\n\n")
        handle.write("| Priority | Candidate | Status | Category | Dataset | Size | Next action |\n")
        handle.write("| ---: | --- | --- | --- | --- | ---: | --- |\n")
        for row in sorted(rows, key=lambda item: int(item.get("priority", "9999") or 9999)):
            handle.write(
                f"| {row.get('priority','')} | `{row.get('candidate_id','')}` | `{row.get('status','')}` | "
                f"{row.get('category','')} | {row.get('dataset_id','')} | {row.get('estimated_download_gb','')} | {row.get('next_action','')} |\n"
            )
        handle.write("\n## Issues\n\n")
        if not issues:
            handle.write("No registry issues found.\n")
        else:
            handle.write("| Severity | Code | Candidate | Message |\n")
            handle.write("| --- | --- | --- | --- |\n")
            for issue in issues:
                handle.write(f"| {issue['severity']} | `{issue['code']}` | `{issue['candidate_id']}` | {issue['message']} |\n")


def main() -> int:
    args = parse_args()
    rows, issues = read_registry(args.registry)
    issues.extend(validate_rows(rows, args.max_added_gb))
    summary = summarize(rows, issues, args)
    write_reports(rows, issues, summary, args.outdir)
    if args.json:
        print(json.dumps({"summary": summary, "issues": issues}, indent=2))
    else:
        print(f"Status: {summary['status']}")
        print(f"Candidates: {summary['candidate_records']}")
        print(f"Workspace size: {summary['workspace_gb']} GB")
        print(f"Report: {args.outdir / 'mag_candidate_registry_summary.md'}")
    return 1 if summary["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())

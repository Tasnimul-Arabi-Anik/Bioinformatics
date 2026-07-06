#!/usr/bin/env python3
"""Audit paper-reproduction candidates before any download or workflow run."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "01_metadata" / "_paper_reproduction" / "paper_reproduction_manifest.tsv"
DEFAULT_OUTDIR = ROOT / "08_reports" / "paper_reproduction"
PUBLIC_DATA_PREFIX = "07_results/_paper_reproduction/"
REQUIRED_COLUMNS = {
    "reproduction_id",
    "status",
    "priority",
    "paper_title",
    "first_author_year",
    "doi",
    "study_type",
    "route",
    "nfcore_pipeline",
    "pipeline_version",
    "dataset_repository",
    "dataset_id",
    "raw_read_urls",
    "estimated_download_bytes",
    "planned_data_location",
    "expected_result",
    "comparison_metric",
    "result_dir",
    "notes",
}
VALID_STATUSES = {"candidate", "ready", "running", "pass", "fail", "blocked", "deferred"}
VALID_ROUTES = {"taxprofiler", "mag", "ampliseq", "funcscan"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit bounded paper-reproduction manifest entries without downloading data."
    )
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST, type=Path, help="Input manifest TSV.")
    parser.add_argument("--outdir", default=DEFAULT_OUTDIR, type=Path, help="Report output directory.")
    parser.add_argument(
        "--max-workspace-gb",
        default=500,
        type=int,
        help="Fail if current workspace usage is at or above this soft cap.",
    )
    parser.add_argument(
        "--max-total-download-gb",
        default=10,
        type=float,
        help="Warn if selected candidate downloads exceed this total size.",
    )
    parser.add_argument(
        "--status",
        default="candidate,ready,running",
        help="Comma-separated statuses to include in download-size accounting.",
    )
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON to stdout.")
    return parser.parse_args()


def workspace_usage_gb(path: Path) -> int:
    total = 0
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [name for name in dirnames if name not in {".git", ".nextflow"}]
        for filename in filenames:
            file_path = Path(dirpath) / filename
            try:
                total += file_path.lstat().st_size
            except OSError:
                continue
    return int(total / (1024**3))


def read_manifest(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    if not path.exists():
        return [], [f"manifest does not exist: {path}"]
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fieldnames = set(reader.fieldnames or [])
        missing = sorted(REQUIRED_COLUMNS - fieldnames)
        errors = [f"manifest missing required columns: {', '.join(missing)}"] if missing else []
        rows = [dict(row) for row in reader]
    return rows, errors


def validate_row(row: dict[str, str], line_number: int) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    rid = row.get("reproduction_id", "")

    def issue(severity: str, code: str, message: str) -> None:
        issues.append(
            {
                "severity": severity,
                "code": code,
                "line": str(line_number),
                "reproduction_id": rid,
                "message": message,
            }
        )

    if not re.fullmatch(r"[A-Za-z0-9_.-]+", rid):
        issue("ERROR", "bad_reproduction_id", "reproduction_id must contain only letters, numbers, dots, underscores, or hyphens")
    if row.get("status") not in VALID_STATUSES:
        issue("ERROR", "bad_status", f"status must be one of: {', '.join(sorted(VALID_STATUSES))}")
    if row.get("route") not in VALID_ROUTES:
        issue("ERROR", "bad_route", f"route must be one of: {', '.join(sorted(VALID_ROUTES))}")
    if not row.get("paper_title") or not row.get("doi"):
        issue("ERROR", "missing_paper", "paper_title and doi are required")
    if not row.get("expected_result") or not row.get("comparison_metric"):
        issue("ERROR", "missing_biology", "expected_result and comparison_metric are required")
    if row.get("pipeline_version", "").lower() in {"latest", "dev", "master", ""}:
        issue("ERROR", "unpinned_pipeline", "pipeline_version must be pinned and not latest/dev/master")

    urls = [url for url in row.get("raw_read_urls", "").split("|") if url]
    if not urls:
        issue("ERROR", "missing_urls", "raw_read_urls must include at least one URL")
    for url in urls:
        if not url.startswith(("https://", "ftp://")):
            issue("ERROR", "bad_url", f"raw read URL is not an allowed remote URL: {url}")

    try:
        download_bytes = int(row.get("estimated_download_bytes", ""))
        if download_bytes <= 0:
            issue("ERROR", "bad_download_size", "estimated_download_bytes must be positive")
    except ValueError:
        issue("ERROR", "bad_download_size", "estimated_download_bytes must be an integer")

    planned_data_location = row.get("planned_data_location", "")
    result_dir = row.get("result_dir", "")
    for label, value in [("planned_data_location", planned_data_location), ("result_dir", result_dir)]:
        if not value.startswith(PUBLIC_DATA_PREFIX):
            issue("ERROR", "bad_location", f"{label} must stay under {PUBLIC_DATA_PREFIX}, not {value}")
        if value.startswith("00_raw/"):
            issue("ERROR", "public_data_in_raw", f"{label} must not place public reproduction data in 00_raw")

    return issues


def write_reports(rows: list[dict[str, str]], issues: list[dict[str, str]], summary: dict[str, object], outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    with (outdir / "paper_reproduction_screening.json").open("w") as handle:
        json.dump({"summary": summary, "issues": issues, "candidates": rows}, handle, indent=2)
        handle.write("\n")

    with (outdir / "paper_reproduction_issues.tsv").open("w", newline="") as handle:
        fieldnames = ["severity", "code", "line", "reproduction_id", "message"]
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fieldnames)
        writer.writeheader()
        for issue in issues:
            writer.writerow(issue)

    with (outdir / "paper_reproduction_screening.md").open("w") as handle:
        handle.write("# Paper Reproduction Screening\n\n")
        handle.write(f"Status: `{summary['status']}`\n\n")
        handle.write(f"Manifest: `{summary['manifest']}`\n\n")
        handle.write(f"Candidates: `{summary['candidate_count']}`\n\n")
        handle.write(f"Selected download estimate: `{summary['selected_download_gb']:.2f} GB`\n\n")
        handle.write(f"Workspace usage: `{summary['workspace_usage_gb']} GB / {summary['max_workspace_gb']} GB`\n\n")
        handle.write("## Candidates\n\n")
        handle.write("| ID | Status | Route | Pipeline | Dataset | Download GB | Expected result |\n")
        handle.write("| --- | --- | --- | --- | --- | ---: | --- |\n")
        for row in rows:
            try:
                download_gb = int(row["estimated_download_bytes"]) / (1024**3)
            except (ValueError, KeyError):
                download_gb = 0
            handle.write(
                f"| {row.get('reproduction_id','')} | {row.get('status','')} | {row.get('route','')} | "
                f"{row.get('nfcore_pipeline','')} {row.get('pipeline_version','')} | "
                f"{row.get('dataset_repository','')}:{row.get('dataset_id','')} | {download_gb:.2f} | "
                f"{row.get('expected_result','')} |\n"
            )
        handle.write("\n## Issues\n\n")
        if not issues:
            handle.write("No blocking manifest issues found.\n")
        else:
            handle.write("| Severity | Code | Candidate | Message |\n")
            handle.write("| --- | --- | --- | --- |\n")
            for issue in issues:
                handle.write(
                    f"| {issue['severity']} | `{issue['code']}` | {issue['reproduction_id']} | {issue['message']} |\n"
                )


def main() -> int:
    args = parse_args()
    rows, manifest_errors = read_manifest(args.manifest)
    issues = [
        {"severity": "ERROR", "code": "manifest", "line": "0", "reproduction_id": "", "message": message}
        for message in manifest_errors
    ]
    for index, row in enumerate(rows, start=2):
        issues.extend(validate_row(row, index))

    selected_statuses = {status.strip() for status in args.status.split(",") if status.strip()}
    selected_bytes = 0
    for row in rows:
        if row.get("status") in selected_statuses:
            try:
                selected_bytes += int(row.get("estimated_download_bytes", "0"))
            except ValueError:
                pass

    workspace_gb = workspace_usage_gb(ROOT)
    if workspace_gb >= args.max_workspace_gb:
        issues.append(
            {
                "severity": "ERROR",
                "code": "workspace_cap",
                "line": "0",
                "reproduction_id": "",
                "message": f"workspace usage {workspace_gb} GB is at or above cap {args.max_workspace_gb} GB",
            }
        )
    selected_download_gb = selected_bytes / (1024**3)
    if selected_download_gb > args.max_total_download_gb:
        issues.append(
            {
                "severity": "WARN",
                "code": "download_size",
                "line": "0",
                "reproduction_id": "",
                "message": f"selected candidate downloads estimate {selected_download_gb:.2f} GB, above {args.max_total_download_gb:.2f} GB",
            }
        )

    has_error = any(issue["severity"] == "ERROR" for issue in issues)
    summary = {
        "status": "FAIL" if has_error else "PASS",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "manifest": str(args.manifest),
        "candidate_count": len(rows),
        "selected_statuses": sorted(selected_statuses),
        "selected_download_gb": selected_download_gb,
        "workspace_usage_gb": workspace_gb,
        "max_workspace_gb": args.max_workspace_gb,
        "report_dir": str(args.outdir),
    }

    write_reports(rows, issues, summary, args.outdir)
    if args.json:
        print(json.dumps({"summary": summary, "issues": issues}, indent=2))
    else:
        print(f"Status: {summary['status']}")
        print(f"Candidates: {len(rows)}")
        print(f"Selected download estimate: {selected_download_gb:.2f} GB")
        print(f"Report: {args.outdir / 'paper_reproduction_screening.md'}")
    return 1 if has_error else 0


if __name__ == "__main__":
    sys.exit(main())

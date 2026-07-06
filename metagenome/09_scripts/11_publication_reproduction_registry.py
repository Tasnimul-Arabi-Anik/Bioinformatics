#!/usr/bin/env python3
"""Validate and summarize the publication-reproduction registry."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "01_metadata" / "_publication_reproduction" / "publication_reproduction_registry.tsv"
DEFAULT_OUTDIR = ROOT / "08_reports" / "publication_reproduction"

REQUIRED_COLUMNS = {
    "publication_id",
    "status",
    "priority",
    "title",
    "authors_year",
    "journal",
    "doi",
    "dataset_repository",
    "dataset_id",
    "input_type",
    "route",
    "recommended_workflow",
    "pipeline_version",
    "estimated_download_gb",
    "run_count",
    "biological_question",
    "figure_targets",
    "expected_claims",
    "current_artifacts",
    "next_action",
    "notes",
    "code_screening_status",
    "author_code_url",
    "author_code_commit",
    "author_code_license",
    "author_code_reuse_decision",
}
VALID_STATUSES = {"PASS", "PASS_WITH_LIMITATIONS", "FAIL", "BLOCKED", "RUNNABLE", "NEEDS_TRIAGE", "DEFERRED"}
VALID_CODE_SCREENING_STATUSES = {"CODE_AVAILABLE", "DOC_ONLY", "NO_CODE_FOUND", "LICENSE_BLOCKED", "ACCESS_BLOCKED", "NOT_SCREENED"}
VALID_ROUTES = {
    "ampliseq",
    "taxprofiler",
    "mouse gut microbiome",
    "human gut microbiome",
    "clinical gut microbiome",
    "animal gut microbiome",
    "wildlife microbiome",
    "built-environment microbiome",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate and summarize publication-reproduction registry records.")
    parser.add_argument("--registry", default=DEFAULT_REGISTRY, type=Path, help="Registry TSV path.")
    parser.add_argument("--outdir", default=DEFAULT_OUTDIR, type=Path, help="Summary output directory.")
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    return parser.parse_args()


def read_registry(path: Path) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    issues: list[dict[str, str]] = []
    if not path.exists():
        return [], [{"severity": "ERROR", "publication_id": "", "code": "missing_registry", "message": f"missing registry: {path}"}]

    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        missing = sorted(REQUIRED_COLUMNS - set(reader.fieldnames or []))
        if missing:
            issues.append(
                {
                    "severity": "ERROR",
                    "publication_id": "",
                    "code": "missing_columns",
                    "message": "missing required columns: " + ", ".join(missing),
                }
            )
        rows = [dict(row) for row in reader]
    return rows, issues


def validate_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    seen: set[str] = set()

    def issue(severity: str, row: dict[str, str], code: str, message: str) -> None:
        issues.append(
            {
                "severity": severity,
                "publication_id": row.get("publication_id", ""),
                "code": code,
                "message": message,
            }
        )

    for row in rows:
        pid = row.get("publication_id", "")
        if not pid:
            issue("ERROR", row, "missing_id", "publication_id is required")
        elif pid in seen:
            issue("ERROR", row, "duplicate_id", f"duplicate publication_id: {pid}")
        seen.add(pid)

        if row.get("status") not in VALID_STATUSES:
            issue("ERROR", row, "bad_status", f"status must be one of: {', '.join(sorted(VALID_STATUSES))}")

        if row.get("code_screening_status") not in VALID_CODE_SCREENING_STATUSES:
            issue("ERROR", row, "bad_code_screening_status", f"code_screening_status must be one of: {', '.join(sorted(VALID_CODE_SCREENING_STATUSES))}")

        if not row.get("doi") or row.get("doi") == "not_applicable":
            if row.get("dataset_repository") != "mockrobiota":
                issue("WARN", row, "missing_doi", "non-mock publication should have a DOI")

        try:
            priority = int(row.get("priority", ""))
            if priority < 1:
                issue("ERROR", row, "bad_priority", "priority must be positive")
        except ValueError:
            issue("ERROR", row, "bad_priority", "priority must be an integer")

        try:
            estimate = float(row.get("estimated_download_gb", ""))
            if estimate < 0:
                issue("ERROR", row, "bad_size", "estimated_download_gb cannot be negative")
            if estimate > 25 and row.get("status") == "RUNNABLE":
                issue("WARN", row, "large_runnable", "RUNNABLE candidate is larger than 25 GB; require manual disk review")
        except ValueError:
            issue("ERROR", row, "bad_size", "estimated_download_gb must be numeric")

        if row.get("status") in {"PASS", "PASS_WITH_LIMITATIONS"} and row.get("current_artifacts") in {"", "not_started"}:
            issue("ERROR", row, "missing_artifacts", "completed records must point to current_artifacts")

        if not row.get("biological_question") or not row.get("expected_claims"):
            issue("ERROR", row, "missing_biology", "biological_question and expected_claims are required")

    return issues


def summarize(rows: list[dict[str, str]], issues: list[dict[str, str]], registry: Path, outdir: Path) -> dict[str, object]:
    status_counts = Counter(row.get("status", "") for row in rows)
    route_counts = Counter(row.get("route", "") for row in rows)
    code_screening_counts = Counter(row.get("code_screening_status", "") for row in rows)
    runnable_gb = 0.0
    for row in rows:
        if row.get("status") == "RUNNABLE":
            try:
                runnable_gb += float(row.get("estimated_download_gb", "0"))
            except ValueError:
                pass

    completed = status_counts["PASS"] + status_counts["PASS_WITH_LIMITATIONS"]
    has_error = any(issue["severity"] == "ERROR" for issue in issues)
    return {
        "status": "FAIL" if has_error else "PASS",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "registry": str(registry),
        "publication_records": len(rows),
        "completed_records": completed,
        "runnable_records": status_counts["RUNNABLE"],
        "runnable_download_gb": round(runnable_gb, 3),
        "status_counts": dict(status_counts),
        "route_counts": dict(route_counts),
        "code_screening_counts": dict(code_screening_counts),
        "issue_count": len(issues),
        "error_count": sum(1 for issue in issues if issue["severity"] == "ERROR"),
        "warning_count": sum(1 for issue in issues if issue["severity"] == "WARN"),
        "outdir": str(outdir),
    }


def write_reports(rows: list[dict[str, str]], issues: list[dict[str, str]], summary: dict[str, object], outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "publication_reproduction_registry_summary.json").write_text(
        json.dumps({"summary": summary, "issues": issues, "records": rows}, indent=2) + "\n"
    )

    with (outdir / "publication_reproduction_registry_summary.tsv").open("w", newline="") as handle:
        fields = [
            "publication_id",
            "status",
            "priority",
            "journal",
            "doi",
            "dataset_id",
            "input_type",
            "route",
            "estimated_download_gb",
            "current_artifacts",
            "next_action",
            "code_screening_status",
            "author_code_url",
            "author_code_reuse_decision",
        ]
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        for row in sorted(rows, key=lambda item: int(item.get("priority", "9999") or 9999)):
            writer.writerow({field: row.get(field, "") for field in fields})

    with (outdir / "publication_reproduction_registry_summary.md").open("w") as handle:
        handle.write("# Publication Reproduction Registry Summary\n\n")
        handle.write(f"Status: `{summary['status']}`\n\n")
        handle.write(f"Publication records: `{summary['publication_records']}`\n\n")
        handle.write(f"Completed records: `{summary['completed_records']}`\n\n")
        handle.write(f"Runnable records: `{summary['runnable_records']}`\n\n")
        handle.write(f"Runnable download estimate: `{summary['runnable_download_gb']} GB`\n\n")
        handle.write("## Status Counts\n\n")
        for status, count in sorted(summary["status_counts"].items()):
            handle.write(f"- `{status}`: {count}\n")
        handle.write("\n## Code Screening Counts\n\n")
        for status, count in sorted(summary["code_screening_counts"].items()):
            handle.write(f"- `{status}`: {count}\n")
        handle.write("\n## Next Runnable Candidates\n\n")
        handle.write("| Priority | ID | Journal | Dataset | Size GB | Next action |\n")
        handle.write("| ---: | --- | --- | --- | ---: | --- |\n")
        for row in sorted(rows, key=lambda item: int(item.get("priority", "9999") or 9999)):
            if row.get("status") == "RUNNABLE":
                handle.write(
                    f"| {row.get('priority','')} | `{row.get('publication_id','')}` | {row.get('journal','')} | "
                    f"{row.get('dataset_id','')} | {row.get('estimated_download_gb','')} | {row.get('next_action','')} |\n"
                )
        handle.write("\n## Issues\n\n")
        if not issues:
            handle.write("No registry issues found.\n")
        else:
            handle.write("| Severity | Code | ID | Message |\n")
            handle.write("| --- | --- | --- | --- |\n")
            for issue in issues:
                handle.write(
                    f"| {issue['severity']} | `{issue['code']}` | `{issue['publication_id']}` | {issue['message']} |\n"
                )


    author_fields = [
        "publication_id",
        "status",
        "code_screening_status",
        "author_code_url",
        "author_code_commit",
        "author_code_license",
        "author_code_reuse_decision",
    ]
    with (outdir / "author_code_screening_summary.tsv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=author_fields)
        writer.writeheader()
        for row in sorted(rows, key=lambda item: int(item.get("priority", "9999") or 9999)):
            writer.writerow({field: row.get(field, "") for field in author_fields})

    def markdown_cell(value: str) -> str:
        return (value or "-").replace("|", "\\|")

    with (outdir / "author_code_screening_summary.md").open("w") as handle:
        handle.write("# Author Code Screening Summary\n\n")
        handle.write(
            "This summary is generated from the publication reproduction registry. "
            "General tool citations such as QIIME 2, DADA2, vegan, GraphPad, SPSS, "
            "or LEfSe are separated from author-provided reproduction scripts.\n\n"
        )
        handle.write("| Publication | Reproduction status | Code screening | Code URL | Reuse decision |\n")
        handle.write("| --- | --- | --- | --- | --- |\n")
        for row in sorted(rows, key=lambda item: int(item.get("priority", "9999") or 9999)):
            code_url = row.get("author_code_url", "") or "-"
            handle.write(
                f"| `{markdown_cell(row.get('publication_id', ''))}` | `{markdown_cell(row.get('status', ''))}` | "
                f"`{markdown_cell(row.get('code_screening_status', ''))}` | {markdown_cell(code_url)} | "
                f"{markdown_cell(row.get('author_code_reuse_decision', ''))} |\n"
            )


def main() -> int:
    args = parse_args()
    rows, issues = read_registry(args.registry)
    issues.extend(validate_rows(rows))
    summary = summarize(rows, issues, args.registry, args.outdir)
    write_reports(rows, issues, summary, args.outdir)
    if args.json:
        print(json.dumps({"summary": summary, "issues": issues}, indent=2))
    else:
        print(f"Status: {summary['status']}")
        print(f"Publication records: {summary['publication_records']}")
        print(f"Completed records: {summary['completed_records']}")
        print(f"Runnable records: {summary['runnable_records']}")
        print(f"Report: {args.outdir / 'publication_reproduction_registry_summary.md'}")
    return 1 if summary["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())

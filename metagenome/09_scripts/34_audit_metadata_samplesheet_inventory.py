#!/usr/bin/env python3
"""Audit metadata, samplesheet, raw-data, and project-readiness inventory."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_consolidation"
TABLE_SUFFIXES = {".csv", ".tsv"}
PATH_COLUMN_HINTS = {
    "read1",
    "read2",
    "fastq_1",
    "fastq_2",
    "short_reads_1",
    "short_reads_2",
    "long_reads",
    "assembly",
    "bins",
    "fasta",
    "input",
}
EMPTY_VALUES = {"", "NA", "N/A", "TBD", "none", "None", "null"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create a non-destructive global inventory of 00_raw, 01_metadata, "
            "02_samplesheets, readiness reports, and samplesheet path references."
        )
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="Workspace root.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    parser.add_argument("--no-write", action="store_true", help="Run checks without writing report files.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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


def is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https", "ftp", "s3", "gs"}


def is_empty(value: Any) -> bool:
    return str(value or "").strip() in EMPTY_VALUES


def read_table(path: Path) -> tuple[list[dict[str, str]], list[str], str]:
    delimiter = "\t" if path.suffix == ".tsv" else ","
    try:
        with path.open(newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            rows = [dict(row) for row in reader]
            return rows, list(reader.fieldnames or []), ""
    except (OSError, csv.Error, UnicodeDecodeError) as exc:
        return [], [], str(exc)


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def classify_project(name: str) -> str:
    if name.startswith("_"):
        return "validation_or_internal"
    if name == "project_a":
        return "demo_or_example"
    return "real_project"


def project_names(root: Path) -> list[str]:
    names: set[str] = set()
    for base in ["00_raw", "01_metadata", "02_samplesheets"]:
        directory = root / base
        if directory.exists():
            names.update(child.name for child in directory.iterdir() if child.is_dir())
    for base in ["08_reports/project_readiness", "08_reports/project_blueprints"]:
        directory = root / base
        if directory.exists():
            names.update(child.name for child in directory.iterdir() if child.is_dir())
    return sorted(names)


def count_files(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(1 for item in path.rglob("*") if item.is_file())


def count_suffix(path: Path, suffixes: tuple[str, ...]) -> int:
    if not path.exists():
        return 0
    return sum(1 for item in path.rglob("*") if item.is_file() and str(item).lower().endswith(suffixes))


def metadata_summary(path: Path) -> tuple[int | str, str, int, int]:
    if not path.exists():
        return "", "", 0, 0
    rows, fields, error = read_table(path)
    if error:
        return "UNREADABLE", "", 0, 0
    input_counts = Counter(row.get("input_type", "") for row in rows if row.get("input_type", ""))
    sample_count = sum(1 for row in rows if row.get("sample", ""))
    return len(rows), ";".join(f"{key}:{value}" for key, value in sorted(input_counts.items())), sample_count, len(fields)


def readiness_record(root: Path, project: str) -> dict[str, Any]:
    payload = load_json(root / "08_reports" / "project_readiness" / project / "readiness_summary.json")
    routes = payload.get("routes", [])
    eligible: list[str] = []
    if isinstance(routes, list):
        for row in routes:
            if isinstance(row, dict) and int(row.get("eligible_rows") or 0) > 0:
                eligible.append(f"{row.get('route')}:{row.get('eligible_rows')}")
    return {
        "readiness_status": payload.get("status", "") if payload else "",
        "readiness_row_count": payload.get("row_count", "") if payload else "",
        "readiness_issue_count": len(payload.get("issues", [])) if isinstance(payload.get("issues"), list) else "",
        "readiness_eligible_routes": ";".join(eligible),
        "readiness_report": relpath(root / "08_reports" / "project_readiness" / project / "readiness_summary.json", root)
        if payload
        else "",
    }


def blueprint_record(root: Path, project: str) -> dict[str, Any]:
    payload = load_json(root / "08_reports" / "project_blueprints" / project / "blueprint_audit.json")
    return {
        "blueprint_status": payload.get("status", "") if payload else "",
        "blueprint_metadata_rows": payload.get("metadata_rows", "") if payload else "",
        "blueprint_enabled_routes": payload.get("enabled_routes", "") if payload else "",
        "blueprint_issue_counts": json.dumps(payload.get("issue_counts", {}), sort_keys=True) if payload else "",
        "blueprint_report": relpath(root / "08_reports" / "project_blueprints" / project / "blueprint_audit.json", root)
        if payload
        else "",
    }


def project_records(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, str]], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    issues: list[dict[str, str]] = []
    cleanup: list[dict[str, Any]] = []
    for project in project_names(root):
        project_class = classify_project(project)
        raw_dir = root / "00_raw" / project
        metadata_dir = root / "01_metadata" / project
        samplesheet_dir = root / "02_samplesheets" / project
        master = metadata_dir / "master_metadata.csv"
        row_count, input_type_counts, sample_count, column_count = metadata_summary(master)
        record: dict[str, Any] = {
            "project": project,
            "project_class": project_class,
            "raw_dir_exists": raw_dir.exists(),
            "raw_size_gb": du_gb(raw_dir),
            "raw_file_count": count_files(raw_dir),
            "raw_fastq_count": count_suffix(raw_dir, (".fastq.gz", ".fq.gz")),
            "metadata_dir_exists": metadata_dir.exists(),
            "metadata_file_count": count_files(metadata_dir),
            "master_metadata": relpath(master, root) if master.exists() else "",
            "master_metadata_rows": row_count,
            "master_metadata_samples": sample_count,
            "master_metadata_columns": column_count,
            "master_input_type_counts": input_type_counts,
            "samplesheet_dir_exists": samplesheet_dir.exists(),
            "samplesheet_file_count": count_files(samplesheet_dir),
        }
        record.update(readiness_record(root, project))
        record.update(blueprint_record(root, project))
        record["next_action"] = project_next_action(record)
        records.append(record)

        if project_class == "real_project":
            if not record["master_metadata"]:
                issues.append({"severity": "WARN", "code": "real_project_missing_master_metadata", "project": project, "message": "real project has no master_metadata.csv"})
            if not record["blueprint_status"]:
                issues.append({"severity": "WARN", "code": "real_project_missing_blueprint_audit", "project": project, "message": "run 09_scripts/24_audit_project_blueprint.py before pipeline execution"})
            elif record["blueprint_status"] != "PASS":
                issues.append({"severity": "WARN", "code": "real_project_blueprint_manual_gate", "project": project, "message": f"blueprint status is {record['blueprint_status']}"})
            if not record["readiness_status"]:
                issues.append({"severity": "WARN", "code": "real_project_missing_readiness_report", "project": project, "message": "run 09_scripts/05_project_readiness_audit.py before pipeline execution"})
            elif record["readiness_status"] != "PASS":
                issues.append({"severity": "WARN", "code": "real_project_readiness_manual_gate", "project": project, "message": f"readiness status is {record['readiness_status']}"})
        if project_class == "demo_or_example" or project in {"_blueprint_demo", "_intake_smoke"}:
            cleanup.append(
                {
                    "candidate_id": f"metadata_project:{project}",
                    "candidate_type": "demo_or_example_metadata",
                    "path": ";".join(
                        relpath(path, root)
                        for path in [raw_dir, metadata_dir, samplesheet_dir]
                        if path.exists()
                    ),
                    "size_gb": round(sum(float(du_gb(path) or 0.0) for path in [raw_dir, metadata_dir, samplesheet_dir]), 3),
                    "recommended_action": "review reports, command stubs, and examples before any cleanup; do not delete automatically",
                    "requires_approval": True,
                    "risk": "demo/example metadata may document workspace scaffolding or tests",
                }
            )
    return records, issues, cleanup


def project_next_action(record: dict[str, Any]) -> str:
    project_class = record["project_class"]
    if project_class == "validation_or_internal":
        return "keep as validation/internal provenance unless a specific cleanup review approves removal"
    if project_class == "demo_or_example":
        return "review before cleanup; do not treat as real project input"
    if not record["master_metadata"]:
        return "create project blueprint and master metadata before analysis"
    blueprint_status = record.get("blueprint_status", "")
    if not blueprint_status:
        return "run project blueprint audit before readiness or pipeline execution"
    if blueprint_status == "FAIL":
        return "fix blueprint errors before readiness or pipeline execution"
    if blueprint_status == "WARN":
        return "resolve or consciously accept blueprint warnings before pipeline execution"
    status = record.get("readiness_status", "")
    if status == "PASS":
        return "ready for route-specific biological/database decision"
    if status == "WARN":
        return "resolve or consciously accept manual readiness warnings before pipeline execution"
    if status == "FAIL":
        return "fix readiness errors before pipeline execution"
    return "run project readiness audit"


def metadata_file_records(root: Path) -> list[dict[str, Any]]:
    rows_out: list[dict[str, Any]] = []
    metadata_root = root / "01_metadata"
    if not metadata_root.exists():
        return rows_out
    for path in sorted(item for item in metadata_root.rglob("*") if item.is_file()):
        rows = []
        fields: list[str] = []
        error = ""
        if path.suffix in TABLE_SUFFIXES:
            rows, fields, error = read_table(path)
        parts = path.relative_to(metadata_root).parts
        project = parts[0] if parts else ""
        rows_out.append(
            {
                "path": relpath(path, root),
                "project": project,
                "project_class": classify_project(project),
                "suffix": path.suffix,
                "size_bytes": path.stat().st_size,
                "table_rows": len(rows) if not error and path.suffix in TABLE_SUFFIXES else "",
                "column_count": len(fields) if fields else "",
                "has_sample_column": "sample" in fields,
                "has_project_column": "project" in fields,
                "has_input_type_column": "input_type" in fields,
                "read_error": error,
            }
        )
    return rows_out


def samplesheet_records(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    records: list[dict[str, Any]] = []
    issues: list[dict[str, str]] = []
    samplesheet_root = root / "02_samplesheets"
    if not samplesheet_root.exists():
        return records, issues
    for path in sorted(item for item in samplesheet_root.rglob("*") if item.is_file() and item.suffix in TABLE_SUFFIXES):
        rows, fields, error = read_table(path)
        parts = path.relative_to(samplesheet_root).parts
        project = parts[0] if parts else ""
        path_refs = inspect_path_references(root, rows, fields)
        record = {
            "path": relpath(path, root),
            "project": project,
            "project_class": classify_project(project),
            "route": infer_route(path, fields),
            "is_template": "template" in path.name.lower() or "needs-local" in path.name.lower(),
            "row_count": len(rows) if not error else "",
            "column_count": len(fields),
            "path_reference_count": path_refs["path_reference_count"],
            "missing_path_reference_count": path_refs["missing_path_reference_count"],
            "relative_path_reference_count": path_refs["relative_path_reference_count"],
            "url_reference_count": path_refs["url_reference_count"],
            "read_error": error,
        }
        records.append(record)
        if error:
            issues.append({"severity": "WARN", "code": "samplesheet_unreadable", "project": project, "message": f"{relpath(path, root)}: {error}"})
        elif record["missing_path_reference_count"] and not record["is_template"]:
            issues.append(
                {
                    "severity": "WARN",
                    "code": "samplesheet_missing_path_reference",
                    "project": project,
                    "message": f"{relpath(path, root)} has {record['missing_path_reference_count']} missing concrete path references",
                }
            )
    return records, issues


def inspect_path_references(root: Path, rows: list[dict[str, str]], fields: list[str]) -> dict[str, int]:
    path_columns = [field for field in fields if is_path_column(field)]
    counts = {"path_reference_count": 0, "missing_path_reference_count": 0, "relative_path_reference_count": 0, "url_reference_count": 0}
    for row in rows:
        for field in path_columns:
            value = str(row.get(field, "")).strip()
            if is_empty(value) or "<" in value or ">" in value:
                continue
            counts["path_reference_count"] += 1
            if is_url(value):
                counts["url_reference_count"] += 1
                continue
            path = Path(value).expanduser()
            if not path.is_absolute():
                counts["relative_path_reference_count"] += 1
                path = root / path
            if not path.exists():
                counts["missing_path_reference_count"] += 1
    return counts


def is_path_column(field: str) -> bool:
    normalized = field.strip().lower()
    if "platform" in normalized or normalized in {"run", "run_accession", "sample", "group"}:
        return False
    if normalized in PATH_COLUMN_HINTS:
        return True
    return any(token in normalized for token in ["fastq", "fasta", "reads", "read_", "assembly", "bins", "path"])


def infer_route(path: Path, fields: list[str]) -> str:
    text = f"{path.name} {' '.join(fields)}".lower()
    if "short_reads" in text or "mag" in text:
        return "mag"
    if "fastq_1" in text and path.suffix == ".tsv":
        return "ampliseq"
    if "fasta" in text and "fastq" not in text:
        return "funcscan"
    if "taxprofiler" in text or "run_accession" in text:
        return "taxprofiler"
    return ""


def raw_records(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    raw_root = root / "00_raw"
    if not raw_root.exists():
        return rows
    for path in sorted(item for item in raw_root.iterdir() if item.is_dir()):
        rows.append(
            {
                "project": path.name,
                "project_class": classify_project(path.name),
                "path": relpath(path, root),
                "size_gb": du_gb(path),
                "file_count": count_files(path),
                "fastq_count": count_suffix(path, (".fastq.gz", ".fq.gz")),
                "fasta_count": count_suffix(path, (".fasta", ".fa", ".fna", ".fasta.gz", ".fa.gz", ".fna.gz")),
                "provenance_file_count": count_suffix(path, (".json", ".tsv", ".md", ".txt")),
            }
        )
    return rows


def write_tsv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("")
        return
    fields = list(rows[0].keys())
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(path: Path, result: dict[str, Any]) -> None:
    summary = result["summary"]
    lines = [
        "# Metadata and Samplesheet Inventory",
        "",
        f"Status: `{summary['status']}`",
        "",
        f"Generated: `{summary['timestamp_utc']}`",
        "",
        "## Summary",
        "",
        f"- Projects/contexts inventoried: `{summary['project_count']}`",
        f"- Real projects: `{summary['real_project_count']}`",
        f"- Metadata files: `{summary['metadata_file_count']}`",
        f"- Samplesheets: `{summary['samplesheet_count']}`",
        f"- Raw roots: `{summary['raw_root_count']}`",
        f"- Samplesheet path references: `{summary['samplesheet_path_reference_count']}`",
        f"- Missing non-template path references: `{summary['missing_samplesheet_path_reference_count']}`",
        f"- Missing template/gated path references: `{summary['template_missing_samplesheet_path_reference_count']}`",
        f"- Cleanup review candidates: `{summary['cleanup_candidate_count']}`",
        f"- Errors: `{summary['error_count']}`",
        f"- Warnings: `{summary['warning_count']}`",
        "",
        "## Project Readiness",
        "",
        "| Project | Class | Raw FASTQ | Master rows | Blueprint | Readiness | Eligible routes | Next action |",
        "| --- | --- | ---: | ---: | --- | --- | --- | --- |",
    ]
    for row in result["projects"]:
        lines.append(
            f"| `{row['project']}` | `{row['project_class']}` | {row['raw_fastq_count']} | {row['master_metadata_rows']} | `{row['blueprint_status']}` | `{row['readiness_status']}` | {row['readiness_eligible_routes']} | {row['next_action']} |"
        )
    lines.extend(
        [
            "",
            "## Samplesheet Path References",
            "",
            "Template and `needs-local-db` samplesheets are allowed to contain placeholder or local-only paths. They are counted separately from concrete non-template samplesheet path failures.",
            "",
        ]
    )
    for row in result["samplesheets"]:
        if row["missing_path_reference_count"] or row["project_class"] == "real_project":
            interpretation = (
                "template/gated references; not counted as concrete missing paths"
                if row["is_template"] and row["missing_path_reference_count"]
                else "concrete references"
            )
            lines.append(
                f"- `{row['path']}`: rows `{row['row_count']}`, path refs `{row['path_reference_count']}`, "
                f"missing `{row['missing_path_reference_count']}`, relative `{row['relative_path_reference_count']}`, "
                f"template `{row['is_template']}`; {interpretation}"
            )
    lines.extend(["", "## Cleanup Position", ""])
    lines.append("Cleanup candidates are review-only. Do not delete demo/example metadata, samplesheets, or raw roots without explicit user approval and provenance review.")
    lines.extend(["", "## Issues", ""])
    if result["issues"]:
        for issue in result["issues"]:
            lines.append(f"- `{issue['severity']}` `{issue['code']}` `{issue.get('project', '')}`: {issue['message']}")
    else:
        lines.append("No WARN or ERROR issues found.")
    lines.extend(
        [
            "",
            "## Report Files",
            "",
            f"- JSON: `{result['outputs']['json']}`",
            f"- Projects TSV: `{result['outputs']['projects']}`",
            f"- Metadata files TSV: `{result['outputs']['metadata_files']}`",
            f"- Samplesheets TSV: `{result['outputs']['samplesheets']}`",
            f"- Raw roots TSV: `{result['outputs']['raw_roots']}`",
            f"- Cleanup candidates TSV: `{result['outputs']['cleanup_candidates']}`",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    outdir = args.outdir if args.outdir.is_absolute() else root / args.outdir
    projects, project_issues, cleanup = project_records(root)
    metadata_files = metadata_file_records(root)
    samplesheets, samplesheet_issues = samplesheet_records(root)
    raw_roots = raw_records(root)
    issues = project_issues + samplesheet_issues
    errors = sum(1 for issue in issues if issue["severity"] == "ERROR")
    warnings = sum(1 for issue in issues if issue["severity"] == "WARN")
    outputs = {
        "json": str(outdir / "metadata_samplesheet_inventory.json"),
        "markdown": str(outdir / "metadata_samplesheet_inventory.md"),
        "projects": str(outdir / "metadata_samplesheet_inventory_projects.tsv"),
        "metadata_files": str(outdir / "metadata_samplesheet_inventory_metadata_files.tsv"),
        "samplesheets": str(outdir / "metadata_samplesheet_inventory_samplesheets.tsv"),
        "raw_roots": str(outdir / "metadata_samplesheet_inventory_raw_roots.tsv"),
        "cleanup_candidates": str(outdir / "metadata_samplesheet_inventory_cleanup_candidates.tsv"),
    }
    summary = {
        "status": "FAIL" if errors else "PASS_WITH_LIMITATIONS" if warnings else "PASS",
        "timestamp_utc": now_utc(),
        "project_count": len(projects),
        "real_project_count": sum(1 for row in projects if row["project_class"] == "real_project"),
        "metadata_file_count": len(metadata_files),
        "samplesheet_count": len(samplesheets),
        "raw_root_count": len(raw_roots),
        "samplesheet_path_reference_count": sum(int(row["path_reference_count"]) for row in samplesheets),
        "missing_samplesheet_path_reference_count": sum(
            int(row["missing_path_reference_count"]) for row in samplesheets if not row["is_template"]
        ),
        "template_missing_samplesheet_path_reference_count": sum(
            int(row["missing_path_reference_count"]) for row in samplesheets if row["is_template"]
        ),
        "cleanup_candidate_count": len(cleanup),
        "error_count": errors,
        "warning_count": warnings,
    }
    result = {
        "summary": summary,
        "issues": issues,
        "projects": projects,
        "metadata_files": metadata_files,
        "samplesheets": samplesheets,
        "raw_roots": raw_roots,
        "cleanup_candidates": cleanup,
        "outputs": outputs,
    }
    if not args.no_write:
        outdir.mkdir(parents=True, exist_ok=True)
        Path(outputs["json"]).write_text(json.dumps(result, indent=2) + "\n")
        write_markdown(Path(outputs["markdown"]), result)
        write_tsv(Path(outputs["projects"]), projects)
        write_tsv(Path(outputs["metadata_files"]), metadata_files)
        write_tsv(Path(outputs["samplesheets"]), samplesheets)
        write_tsv(Path(outputs["raw_roots"]), raw_roots)
        write_tsv(Path(outputs["cleanup_candidates"]), cleanup)
    if args.json:
        print(json.dumps({"summary": summary, "issues": issues}, indent=2))
    else:
        print(f"Status: {summary['status']}")
        print(f"Errors: {errors}")
        print(f"Warnings: {warnings}")
        if not args.no_write:
            print(f"Report: {outputs['markdown']}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Audit result, report, and run-command provenance across the workspace."""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_consolidation"
RESULT_ROOT = ROOT / "07_results"
REPORT_ROOT = ROOT / "08_reports"
RUN_ROOT = ROOT / "06_runs"
REPORT_SUFFIXES = {".json", ".md", ".tsv", ".txt", ".html", ".png", ".svg", ".binning"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create a non-destructive inventory of result roots, report/provenance files, "
            "run commands, sizes, and review-only cleanup candidates."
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


def normalize(value: str) -> str:
    return "".join(char.lower() if char.isalnum() else "_" for char in value).strip("_")


def path_contains_id(path: Path, record_id: str) -> bool:
    return normalize(record_id) in normalize(str(path))


def aliases_for_record(record_id: str, category: str) -> set[str]:
    aliases = {record_id}
    if "_srr" in record_id.lower():
        aliases.add(record_id.lower().split("_srr", 1)[0])
    if category == "mock_validation" and record_id.startswith("zymo_d6306"):
        aliases.add("zymo_d6306")
    return {alias for alias in aliases if alias}


def path_matches_aliases(path: Path, aliases: set[str]) -> bool:
    normalized_path = normalize(str(path))
    return any(normalize(alias) in normalized_path for alias in aliases)


def infer_category(path: Path) -> tuple[str, str, str]:
    parts = path.parts
    if not parts:
        return "unknown", "", ""
    first = parts[0]
    if first in {"_blueprint_demo", "_intake_smoke"}:
        return "demo_or_smoke", first, ""
    if first == "_validation":
        return "technical_validation", parts[1] if len(parts) > 1 else "", infer_route_from_name(parts[1] if len(parts) > 1 else "")
    if first == "_mag_biological_validation":
        return "mag_biological_validation", parts[1] if len(parts) > 1 else "", "mag"
    if first == "_mock_validation":
        return "mock_validation", parts[1] if len(parts) > 1 else "", "taxprofiler"
    if first == "_paper_reproduction":
        return "paper_reproduction", parts[1] if len(parts) > 1 else "", infer_route_from_parts(parts)
    if first == "_publication_reproduction":
        return "publication_reproduction", parts[1] if len(parts) > 1 else "", infer_route_from_parts(parts)
    return "real_or_example_project", first, infer_route_from_parts(parts)


def infer_route_from_name(name: str) -> str:
    for route in ["taxprofiler", "ampliseq", "funcscan", "mag"]:
        if name.startswith(route) or f"/{route}" in name:
            return route
    return ""


def infer_route_from_parts(parts: tuple[str, ...] | list[str]) -> str:
    for route in ["taxprofiler", "ampliseq", "funcscan", "mag"]:
        if route in parts:
            return route
    joined = "/".join(parts)
    return infer_route_from_name(joined)


def result_record_paths(result_root: Path) -> list[Path]:
    if not result_root.exists():
        return []
    records: list[Path] = []
    for child in sorted(path for path in result_root.iterdir() if path.is_dir()):
        name = child.name
        if name == "_validation":
            records.extend(sorted(path for path in child.iterdir() if path.is_dir()))
        elif name in {"_mag_biological_validation", "_mock_validation", "_paper_reproduction", "_publication_reproduction"}:
            records.extend(sorted(path for path in child.iterdir() if path.is_dir()))
        else:
            records.append(child)
    return records


def report_records(root: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    if not root.exists():
        return rows
    for path in sorted(item for item in root.rglob("*") if item.is_file() and item.suffix in REPORT_SUFFIXES):
        if "workspace_consolidation" in path.parts and path.name.startswith("result_provenance_inventory"):
            continue
        status = ""
        pipeline = ""
        version = ""
        if path.suffix == ".json":
            try:
                payload = json.loads(path.read_text())
                if isinstance(payload, dict):
                    status = str(payload.get("status") or payload.get("summary", {}).get("status") or "")
                    pipeline = str(payload.get("pipeline") or payload.get("summary", {}).get("pipeline") or "")
                    version = str(payload.get("version") or payload.get("summary", {}).get("version") or "")
            except (OSError, json.JSONDecodeError):
                status = "UNREADABLE_JSON"
        rows.append(
            {
                "path": relpath(path, ROOT),
                "report_area": path.relative_to(root).parts[0] if len(path.relative_to(root).parts) > 1 else "",
                "suffix": path.suffix,
                "size_bytes": path.stat().st_size if path.exists() else None,
                "status": status,
                "pipeline": pipeline,
                "version": version,
            }
        )
    return rows


def run_command_records(root: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    if not root.exists():
        return rows
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        if ".nextflow" in path.parts or path.name.startswith("."):
            continue
        if path.suffix not in {".sh", ".md", ".tsv"}:
            continue
        text = ""
        try:
            if path.stat().st_size < 2_000_000:
                text = path.read_text(errors="ignore")
        except OSError:
            text = ""
        rows.append(
            {
                "path": relpath(path, ROOT),
                "area": path.relative_to(root).parts[0] if len(path.relative_to(root).parts) > 1 else "",
                "size_bytes": path.stat().st_size if path.exists() else None,
                "is_shell": path.suffix == ".sh",
                "mentions_nextflow": "nextflow" in text or "run_" in path.name,
                "mentions_download": "download" in text.lower() or "download" in path.name.lower(),
                "mentions_cleanup": "cleanup" in text.lower() or "cleanup" in path.name.lower(),
            }
        )
    return rows


def count_files(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for _, _, files in os.walk(path):
        total += len(files)
    return total


def result_records(result_root: Path, reports: list[dict[str, object]], commands: list[dict[str, object]]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for path in result_record_paths(result_root):
        rel = path.relative_to(result_root)
        category, record_id, route = infer_category(path.relative_to(result_root))
        aliases = aliases_for_record(record_id or path.name, category)
        matching_reports = [row["path"] for row in reports if path_matches_aliases(Path(str(row["path"])), aliases)]
        matching_commands = [row["path"] for row in commands if path_matches_aliases(Path(str(row["path"])), aliases)]
        pipeline_info = list(path.rglob("pipeline_info"))
        multiqc = list(path.rglob("multiqc"))
        input_dirs = list(path.rglob("input"))
        truth_dirs = list(path.rglob("truth")) + list(path.rglob("direct_truth_scoring"))
        json_statuses = sorted({str(row["status"]) for row in reports if row["path"] in matching_reports and row["status"]})
        review_class = classify_result(category, matching_reports, matching_commands, pipeline_info, path)
        rows.append(
            {
                "record_id": record_id or path.name,
                "category": category,
                "route": route,
                "path": str(result_root / rel),
                "relative_path": str(Path("07_results") / rel),
                "size_gb": format_gb(du_bytes(path)),
                "file_count": count_files(path),
                "pipeline_info_dirs": len(pipeline_info),
                "multiqc_dirs": len(multiqc),
                "input_dirs": len(input_dirs),
                "truth_or_scoring_dirs": len(truth_dirs),
                "matching_report_count": len(matching_reports),
                "matching_reports": ";".join(sorted(str(item) for item in matching_reports)[:20]),
                "matching_command_count": len(matching_commands),
                "matching_commands": ";".join(sorted(str(item) for item in matching_commands)[:20]),
                "report_statuses": ";".join(json_statuses),
                "review_class": review_class,
                "approval_required_for_cleanup": True if review_class.startswith("REVIEW_") else False,
            }
        )
    return rows


def classify_result(category: str, reports: list[object], commands: list[object], pipeline_info: list[Path], path: Path) -> str:
    if category == "demo_or_smoke":
        return "REVIEW_DEMO_OR_SMOKE"
    if category == "technical_validation" and not reports:
        return "REVIEW_UNREPORTED_TECHNICAL_VALIDATION"
    if path.name == "project_a":
        return "REVIEW_EXAMPLE_PROJECT"
    if not reports and not commands and not pipeline_info:
        return "REVIEW_UNREPORTED_RESULT_ROOT"
    if reports:
        return "KEEP_REPORTED"
    if commands or pipeline_info:
        return "KEEP_PROVENANCE"
    return "REVIEW_MANUAL"


def cleanup_candidates(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    candidates: list[dict[str, object]] = []
    for row in rows:
        review_class = str(row["review_class"])
        if not review_class.startswith("REVIEW_"):
            continue
        candidates.append(
            {
                "candidate_id": f"result_root:{row['relative_path']}",
                "candidate_type": review_class.lower(),
                "path": row["path"],
                "size_gb": row["size_gb"],
                "recommended_action": "review reports, run commands, and provenance before any cleanup; do not delete automatically",
                "requires_approval": True,
                "risk": "result directories may be needed for validation, manuscript comparison, or future reproducibility",
            }
        )
    return candidates


def write_tsv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        path.write_text("")
        return
    fields = list(rows[0].keys())
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(path: Path, result: dict[str, object]) -> None:
    summary = result["summary"]
    lines = [
        "# Result Provenance Inventory",
        "",
        f"Status: `{summary['status']}`",
        "",
        f"Generated: `{summary['timestamp_utc']}`",
        "",
        "## Summary",
        "",
        f"- Result records: `{summary['result_record_count']}`",
        f"- Report files inventoried: `{summary['report_file_count']}`",
        f"- Run/provenance command files inventoried: `{summary['run_command_count']}`",
        f"- Result size inventoried: `{summary['result_size_gb']}` GB",
        f"- Cleanup review candidates: `{summary['cleanup_candidate_count']}`",
        f"- Cleanup candidate size: `{summary['cleanup_candidate_size_gb']}` GB",
        f"- Warnings: `{summary['warning_count']}`",
        "",
        "## Category Counts",
        "",
    ]
    for key, value in sorted(summary["category_counts"].items()):
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Review Classes", ""])
    for key, value in sorted(summary["review_class_counts"].items()):
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Largest Result Records", ""])
    for row in sorted(result["result_records"], key=lambda item: float(item["size_gb"] or 0), reverse=True)[:15]:
        lines.append(
            f"- `{row['relative_path']}` ({row['size_gb']} GB): `{row['review_class']}`, reports `{row['matching_report_count']}`, commands `{row['matching_command_count']}`"
        )
    lines.extend(["", "## Cleanup Position", ""])
    lines.append(
        f"Cleanup candidates are review-only and currently total `{summary['cleanup_candidate_size_gb']}` GB. Do not delete result directories unless reports, run commands, provenance, and biological interpretation needs have been reviewed and the user explicitly approves cleanup."
    )
    lines.extend(["", "## Issues", ""])
    if result["issues"]:
        for issue in result["issues"]:
            lines.append(f"- `{issue['severity']}` `{issue['code']}` `{issue['path']}`: {issue['message']}")
    else:
        lines.append("No WARN or ERROR issues found.")
    lines.extend(
        [
            "",
            "## Report Files",
            "",
            f"- JSON: `{result['outputs']['json']}`",
            f"- Result records TSV: `{result['outputs']['result_records']}`",
            f"- Report records TSV: `{result['outputs']['report_records']}`",
            f"- Run command records TSV: `{result['outputs']['run_command_records']}`",
            f"- Cleanup candidates TSV: `{result['outputs']['cleanup_candidates']}`",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def issue_records(rows: list[dict[str, object]]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    for row in rows:
        if str(row["review_class"]).startswith("REVIEW_"):
            issues.append(
                {
                    "severity": "WARN",
                    "code": "result_root_needs_review_before_cleanup",
                    "path": str(row["relative_path"]),
                    "message": f"{row['review_class']} with size {row['size_gb']} GB",
                }
            )
    return issues


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    outdir = args.outdir if args.outdir.is_absolute() else root / args.outdir
    reports = report_records(root / REPORT_ROOT.relative_to(ROOT))
    commands = run_command_records(root / RUN_ROOT.relative_to(ROOT))
    results = result_records(root / RESULT_ROOT.relative_to(ROOT), reports, commands)
    candidates = cleanup_candidates(results)
    issues = issue_records(results)
    warnings = sum(1 for issue in issues if issue["severity"] == "WARN")
    errors = sum(1 for issue in issues if issue["severity"] == "ERROR")
    category_counts = dict(Counter(str(row["category"]) for row in results))
    review_class_counts = dict(Counter(str(row["review_class"]) for row in results))
    outputs = {
        "json": str(outdir / "result_provenance_inventory.json"),
        "markdown": str(outdir / "result_provenance_inventory.md"),
        "result_records": str(outdir / "result_provenance_inventory_result_records.tsv"),
        "report_records": str(outdir / "result_provenance_inventory_report_records.tsv"),
        "run_command_records": str(outdir / "result_provenance_inventory_run_commands.tsv"),
        "cleanup_candidates": str(outdir / "result_provenance_inventory_cleanup_candidates.tsv"),
    }
    summary = {
        "status": "FAIL" if errors else "PASS_WITH_LIMITATIONS" if warnings else "PASS",
        "timestamp_utc": now_utc(),
        "result_record_count": len(results),
        "report_file_count": len(reports),
        "run_command_count": len(commands),
        "result_size_gb": round(sum(float(row["size_gb"] or 0) for row in results), 3),
        "cleanup_candidate_count": len(candidates),
        "cleanup_candidate_size_gb": round(sum(float(row["size_gb"] or 0) for row in candidates), 3),
        "warning_count": warnings,
        "error_count": errors,
        "category_counts": category_counts,
        "review_class_counts": review_class_counts,
    }
    payload = {
        "summary": summary,
        "issues": issues,
        "result_records": results,
        "report_records": reports,
        "run_command_records": commands,
        "cleanup_candidates": candidates,
        "outputs": outputs,
    }
    if not args.no_write:
        outdir.mkdir(parents=True, exist_ok=True)
        Path(outputs["json"]).write_text(json.dumps(payload, indent=2) + "\n")
        write_markdown(Path(outputs["markdown"]), payload)
        write_tsv(Path(outputs["result_records"]), results)
        write_tsv(Path(outputs["report_records"]), reports)
        write_tsv(Path(outputs["run_command_records"]), commands)
        write_tsv(Path(outputs["cleanup_candidates"]), candidates)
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

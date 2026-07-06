#!/usr/bin/env python3
"""Audit durable references into the volatile Nextflow work cache."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_consolidation"
DEFAULT_WORK_DIR = ROOT / "work"
DEFAULT_SCAN_PATHS = [
    "AGENTS.md",
    "README.md",
    "docs",
    "01_metadata",
    "02_samplesheets",
    "03_databases",
    "05_configs",
    "06_runs",
    "08_reports",
    "09_scripts",
    "templates",
    "smoke_test.sh",
]
GENERATED_SCAN_PATHS = ["07_results", "10_logs"]
TEXT_EXTENSIONS = {
    "",
    ".cfg",
    ".conf",
    ".config",
    ".csv",
    ".json",
    ".log",
    ".md",
    ".nf",
    ".py",
    ".rst",
    ".sh",
    ".tsv",
    ".txt",
    ".yaml",
    ".yml",
}
WORK_PATH_RE = re.compile(
    r"(?P<absolute>/[^\s`'\"|,;(){}\[\]]*/work/[^\s`'\"|,;(){}\[\]]+)"
    r"|(?P<relative>(?<![A-Za-z0-9_./-])work/[^\s`'\"|,;(){}\[\]]+)"
)
TRAILING_PUNCTUATION = ".,:;)]}"
NON_REUSABLE_WORK_MARKERS = (
    "FOUND_NOT_REUSABLE",
    "technical_test_cache",
    "do_not_link",
    "not a biologically meaningful database",
    "not suitable",
    "volatile nextflow work directory",
    "volatile nextflow work",
)
HISTORICAL_REUSE_SCAN_FILES = {
    "existing_database_reuse_scan_20260703.tsv",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Find durable references to work/ cache artifacts, inventory large work files, "
            "and write review reports without deleting or moving data."
        )
    )
    parser.add_argument("--root", type=Path, default=ROOT, help="Workspace root.")
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK_DIR, help="Nextflow work cache directory.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument(
        "--scan-path",
        action="append",
        default=[],
        help="Additional file or directory to scan for work/ references. May be repeated.",
    )
    parser.add_argument(
        "--include-generated",
        action="store_true",
        help="Also scan generated 07_results and 10_logs files. This can produce many references.",
    )
    parser.add_argument(
        "--max-scan-mb",
        type=float,
        default=10.0,
        help="Skip individual text files larger than this size while scanning references.",
    )
    parser.add_argument(
        "--large-threshold-gb",
        type=float,
        default=1.0,
        help="Record work-cache files at or above this size in the large-file inventory.",
    )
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


def format_gb(size: int | None) -> float | None:
    if size is None:
        return None
    return round(size / (1024**3), 3)


def du_bytes(path: Path) -> int | None:
    if not path.exists() and not path.is_symlink():
        return None
    try:
        result = subprocess.run(["du", "-s", "-B1", str(path)], check=True, text=True, capture_output=True)
        return int(result.stdout.split()[0])
    except (OSError, subprocess.CalledProcessError, ValueError, IndexError):
        return None


def clean_match(value: str) -> str:
    while value and value[-1] in TRAILING_PUNCTUATION:
        value = value[:-1]
    return value


def is_placeholder_work_path(raw_path: str) -> bool:
    if any(marker in raw_path for marker in ("<", ">", "...")):
        return True
    if raw_path in {"work/cache", "work/output"}:
        return True
    if raw_path.startswith("work/"):
        first_part = raw_path.split("/", 2)[1] if "/" in raw_path else ""
        if not re.fullmatch(r"[A-Fa-f0-9]{2}", first_part) and not first_part.startswith(("stage-", "collect-file")):
            return True
    return False


def non_reusable_work_context(line: str) -> bool:
    lower = line.lower()
    return any(marker.lower() in lower for marker in NON_REUSABLE_WORK_MARKERS)


def is_text_candidate(path: Path, max_bytes: int) -> tuple[bool, str]:
    if not path.is_file() or path.is_symlink():
        return False, "not_regular_file"
    if path.name.startswith("."):
        return False, "hidden_file"
    if path.suffix.lower() not in TEXT_EXTENSIONS:
        return False, "unsupported_extension"
    try:
        size = path.stat().st_size
    except OSError:
        return False, "stat_failed"
    if size > max_bytes:
        return False, "too_large"
    try:
        with path.open("rb") as handle:
            chunk = handle.read(4096)
    except OSError:
        return False, "read_failed"
    if b"\x00" in chunk:
        return False, "binary"
    return True, ""


def iter_scan_files(root: Path, paths: list[Path], max_bytes: int) -> tuple[list[Path], list[dict[str, object]]]:
    files: list[Path] = []
    skipped: list[dict[str, object]] = []
    report_prefix = root / "08_reports" / "workspace_consolidation"
    generated_names = {
        "work_cache_reference_audit.json",
        "work_cache_reference_audit.md",
        "work_cache_reference_audit_references.tsv",
        "work_cache_reference_audit_large_files.tsv",
        "work_cache_reference_audit_cleanup_candidates.tsv",
        "work_cache_reference_audit_skipped_files.tsv",
        "comprehensive_workspace_readiness.json",
        "comprehensive_workspace_readiness.md",
        "comprehensive_workspace_readiness_source_audits.tsv",
        "comprehensive_workspace_readiness_routes.tsv",
        "comprehensive_workspace_readiness_databases.tsv",
        "comprehensive_workspace_readiness_reproduction_evidence.tsv",
        "comprehensive_workspace_readiness_project_readiness.tsv",
        "comprehensive_workspace_readiness_cleanup_gates.tsv",
        "comprehensive_workspace_readiness_cleanup_candidates.tsv",
        "comprehensive_workspace_readiness_next_actions.tsv",
        # Reviewer-facing roll-ups summarize cleanup candidates and must not protect
        # work-cache paths merely because they mention them.
        "cleanup_review_packet.md",
    }
    for entry in paths:
        path = entry if entry.is_absolute() else root / entry
        if not path.exists():
            skipped.append({"path": str(path), "reason": "missing_scan_path", "size_bytes": None})
            continue
        candidates: list[Path]
        if path.is_dir():
            candidates = []
            for dirpath, dirnames, filenames in os.walk(path):
                current = Path(dirpath)
                dirnames[:] = [name for name in dirnames if name not in {".git", "__pycache__", ".nextflow"}]
                for filename in filenames:
                    candidates.append(current / filename)
        else:
            candidates = [path]
        for candidate in candidates:
            if candidate.resolve() == Path(__file__).resolve():
                continue
            if candidate.parent == report_prefix and candidate.name in generated_names:
                continue
            ok, reason = is_text_candidate(candidate, max_bytes)
            if ok:
                files.append(candidate)
            elif reason in {"too_large", "read_failed", "stat_failed"}:
                size = candidate.stat().st_size if candidate.exists() and candidate.is_file() else None
                skipped.append({"path": str(candidate), "reason": reason, "size_bytes": size})
    return sorted(set(files)), skipped


def source_category(path: Path, root: Path) -> str:
    relative = relpath(path, root)
    if path.name in HISTORICAL_REUSE_SCAN_FILES:
        return "historical_reuse_scan"
    if relative.startswith(("07_results/", "10_logs/")):
        return "generated_provenance"
    if relative.startswith(("08_reports/", "docs/", "01_metadata/", "03_databases/", "05_configs/", "06_runs/", "09_scripts/")):
        return "durable_workspace_record"
    return "workspace_record"


def resolve_work_path(raw_path: str, root: Path) -> Path | None:
    if is_placeholder_work_path(raw_path):
        return None
    path = Path(raw_path)
    if path.is_absolute():
        return path
    return root / path


def normalized_path(path: Path) -> str:
    try:
        return str(path.resolve())
    except OSError:
        return str(path)


def storage_successor_index(root: Path) -> dict[str, dict[str, object]]:
    """Map verified work-cache database sources to promoted storage targets."""
    index: dict[str, dict[str, object]] = {}
    report_dir = root / "08_reports" / "workspace_consolidation"
    for report in report_dir.glob("*storage_copy_verification.json"):
        try:
            data = json.loads(report.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if data.get("status") != "PASS":
            continue
        source_raw = str(data.get("source_root") or "")
        target_raw = str(data.get("target_root") or "")
        if not source_raw or not target_raw or "/work/" not in source_raw:
            continue
        target = Path(target_raw).expanduser()
        if not (target.exists() or target.is_symlink()):
            continue
        source = Path(source_raw).expanduser()
        index[normalized_path(source)] = {
            "target_root": str(target),
            "verification_file": relpath(report, root),
            "checked_files": data.get("checked_files", ""),
        }
    return index


def storage_successor_for(
    resolved: Path | None, storage_successors: dict[str, dict[str, object]]
) -> dict[str, object] | None:
    if not resolved:
        return None
    return storage_successors.get(normalized_path(resolved))


def classify_reference(
    raw_path: str,
    resolved: Path | None,
    category: str,
    storage_successor: dict[str, object] | None,
    non_reusable_context: bool,
) -> tuple[str, str, bool]:
    if is_placeholder_work_path(raw_path):
        return "PLACEHOLDER", "documentation placeholder; no concrete cache dependency", False
    if category == "historical_reuse_scan":
        return (
            "HISTORICAL_REUSE_SCAN_CANDIDATE",
            "historical pre-build reuse-scan evidence; do not treat this work-cache path as a current durable reference",
            False,
        )
    exists = bool(resolved and (resolved.exists() or resolved.is_symlink()))
    if non_reusable_context:
        return (
            "DOCUMENTED_NON_REUSABLE_WORK_SOURCE",
            "documented as a non-reusable technical cache; do not preserve as a database, "
            "but cleanup still requires explicit approval",
            False,
        )
    if storage_successor:
        return (
            "PROMOTED_STORAGE_SOURCE_PRESENT",
            "verified storage successor exists at "
            f"{storage_successor['target_root']}; source does not need preservation by this reference",
            False,
        )
    if category == "generated_provenance":
        if exists:
            return "GENERATED_REFERENCE_PRESENT", "generated provenance; not enough by itself to preserve the cache", False
        return "GENERATED_REFERENCE_MISSING", "generated provenance points to a missing cache path", False
    if exists:
        return "DURABLE_REFERENCE_PRESENT", "preserve or copy this artifact before any work-cache cleanup", True
    return "DURABLE_REFERENCE_MISSING", "durable record points to a missing cache path; review before relying on this record", False


def scan_references(
    root: Path, files: list[Path], storage_successors: dict[str, dict[str, object]]
) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    seen: set[tuple[str, int, str]] = set()
    for path in files:
        category = source_category(path, root)
        try:
            with path.open("r", encoding="utf-8", errors="ignore") as handle:
                for line_number, line in enumerate(handle, start=1):
                    for match in WORK_PATH_RE.finditer(line):
                        raw_path = clean_match(match.group("absolute") or match.group("relative") or "")
                        if not raw_path:
                            continue
                        key = (str(path), line_number, raw_path)
                        if key in seen:
                            continue
                        seen.add(key)
                        resolved = resolve_work_path(raw_path, root)
                        storage_successor = storage_successor_for(resolved, storage_successors)
                        non_reusable_context = non_reusable_work_context(line)
                        classification, recommendation, preserve = classify_reference(
                            raw_path, resolved, category, storage_successor, non_reusable_context
                        )
                        exists = bool(resolved and (resolved.exists() or resolved.is_symlink()))
                        path_type = ""
                        size = None
                        realpath = ""
                        if exists and resolved:
                            path_type = "directory" if resolved.is_dir() else "file" if resolved.is_file() else "other"
                            size = du_bytes(resolved)
                            try:
                                realpath = str(resolved.resolve())
                            except OSError:
                                realpath = str(resolved)
                        records.append(
                            {
                                "source_file": relpath(path, root),
                                "line": line_number,
                                "source_category": category,
                                "raw_path": raw_path,
                                "resolved_path": str(resolved) if resolved else "",
                                "realpath": realpath,
                                "exists": exists,
                                "path_type": path_type,
                                "size_gb": format_gb(size),
                                "classification": classification,
                                "storage_successor": (
                                    str(storage_successor.get("target_root", "")) if storage_successor else ""
                                ),
                                "storage_verification": (
                                    str(storage_successor.get("verification_file", "")) if storage_successor else ""
                                ),
                                "non_reusable_context": non_reusable_context,
                                "preserve_before_cleanup": preserve,
                                "recommendation": recommendation,
                            }
                        )
        except OSError:
            continue
    return records


def is_under(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def count_task_dirs(work_dir: Path) -> int:
    if not work_dir.exists():
        return 0
    count = 0
    for prefix in work_dir.iterdir():
        if not prefix.is_dir():
            continue
        try:
            count += sum(1 for child in prefix.iterdir() if child.is_dir())
        except OSError:
            continue
    return count


def large_file_inventory(work_dir: Path, threshold_bytes: int, protected_paths: list[Path]) -> list[dict[str, object]]:
    if not work_dir.exists():
        return []
    rows: list[dict[str, object]] = []
    for dirpath, _, filenames in os.walk(work_dir):
        current = Path(dirpath)
        for filename in filenames:
            path = current / filename
            if path.is_symlink():
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size < threshold_bytes:
                continue
            protected_by = [str(item) for item in protected_paths if path == item or is_under(path, item)]
            rows.append(
                {
                    "path": str(path),
                    "size_gb": format_gb(size),
                    "protected_by_durable_reference_count": len(protected_by),
                    "protected_by_durable_reference": ";".join(protected_by[:5]),
                    "review_class": "PRESERVE_REFERENCED" if protected_by else "REVIEW_BEFORE_CLEANUP",
                }
            )
    return sorted(rows, key=lambda row: float(row["size_gb"] or 0), reverse=True)


def cleanup_candidates(large_files: list[dict[str, object]]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for row in large_files:
        if row["review_class"] != "REVIEW_BEFORE_CLEANUP":
            continue
        rel_id = str(row["path"]).split("/work/", 1)[-1].replace("/", ":")
        rows.append(
            {
                "candidate_id": "work_large_file:" + rel_id,
                "candidate_type": "large_unreferenced_work_file",
                "path": row["path"],
                "size_gb": row["size_gb"],
                "recommended_action": (
                    "review related run outputs and Nextflow resume needs; remove only after explicit user approval"
                ),
                "requires_approval": True,
                "risk": "work cache files may be needed for resume, provenance, or validation scoring",
            }
        )
    return rows


def issue_records(references: list[dict[str, object]], skipped: list[dict[str, object]]) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    for row in references:
        classification = str(row["classification"])
        if classification == "DURABLE_REFERENCE_MISSING":
            issues.append(
                {
                    "severity": "WARN",
                    "code": "durable_work_reference_missing",
                    "path": str(row["source_file"]),
                    "message": f"line {row['line']} references missing path {row['raw_path']}",
                }
            )
        elif classification == "PLACEHOLDER":
            issues.append(
                {
                    "severity": "INFO",
                    "code": "placeholder_work_reference",
                    "path": str(row["source_file"]),
                    "message": f"line {row['line']} contains placeholder {row['raw_path']}",
                }
            )
        elif classification == "DOCUMENTED_NON_REUSABLE_WORK_SOURCE":
            issues.append(
                {
                    "severity": "INFO",
                    "code": "documented_non_reusable_work_source",
                    "path": str(row["source_file"]),
                    "message": f"line {row['line']} documents non-reusable work-cache source {row['raw_path']}",
                }
            )
        elif classification == "HISTORICAL_REUSE_SCAN_CANDIDATE":
            issues.append(
                {
                    "severity": "INFO",
                    "code": "historical_reuse_scan_work_candidate",
                    "path": str(row["source_file"]),
                    "message": f"line {row['line']} records historical reuse-scan candidate {row['raw_path']}",
                }
            )
    for row in skipped:
        if row["reason"] == "missing_scan_path":
            issues.append(
                {
                    "severity": "INFO",
                    "code": "missing_optional_scan_path",
                    "path": str(row["path"]),
                    "message": "optional scan path is absent",
                }
            )
        elif row["reason"] == "too_large":
            issues.append(
                {
                    "severity": "INFO",
                    "code": "scan_file_too_large",
                    "path": str(row["path"]),
                    "message": "file skipped by --max-scan-mb gate",
                }
            )
    return issues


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
        "# Work Cache Reference Audit",
        "",
        f"Status: `{summary['status']}`",
        "",
        f"Generated: `{summary['timestamp_utc']}`",
        "",
        "## Summary",
        "",
        f"- Work directory: `{summary['work_dir']}`",
        f"- Work size: `{summary['work_size_gb']}` GB",
        f"- Work task directories: `{summary['work_task_dirs']}`",
        f"- Scanned files: `{summary['scanned_files']}`",
        f"- Work references: `{summary['reference_count']}`",
        f"- Durable references present: `{summary['durable_reference_present_count']}`",
        f"- Durable references missing: `{summary['durable_reference_missing_count']}`",
        f"- Promoted storage source references: `{summary['promoted_storage_source_count']}`",
        f"- Documented non-reusable work sources: `{summary['documented_non_reusable_source_count']}`",
        f"- Historical reuse-scan candidates: `{summary['historical_reuse_scan_candidate_count']}`",
        f"- Placeholder references: `{summary['placeholder_count']}`",
        f"- Large work files >= threshold: `{summary['large_file_count']}`",
        f"- Cleanup review candidates: `{summary['cleanup_candidate_count']}`",
        "",
        "## Cleanup Position",
        "",
        "This audit is non-destructive. Treat listed cleanup candidates as review items, not deletion instructions.",
        "Do not prune `work/` until durable references have been copied, regenerated, or explicitly accepted as disposable.",
        "Documented non-reusable work sources are not preservation requirements, but deleting them is still approval-gated.",
        "",
        "## Durable References",
        "",
    ]
    durable = [row for row in result["references"] if str(row["classification"]).startswith("DURABLE_")]
    if durable:
        for row in durable[:40]:
            lines.append(
                f"- `{row['classification']}` `{row['raw_path']}` from `{row['source_file']}:{row['line']}` "
                f"exists=`{row['exists']}` size_gb=`{row['size_gb']}`"
            )
        if len(durable) > 40:
            lines.append(f"- Additional durable references are listed in `{result['outputs']['references']}`.")
    else:
        lines.append("No concrete durable work-cache references found.")
    lines.extend(["", "## Promoted Storage Sources", ""])
    promoted = [row for row in result["references"] if row["classification"] == "PROMOTED_STORAGE_SOURCE_PRESENT"]
    if promoted:
        for row in promoted[:40]:
            lines.append(
                f"- `{row['raw_path']}` from `{row['source_file']}:{row['line']}` has verified storage successor "
                f"`{row['storage_successor']}` via `{row['storage_verification']}`"
            )
        if len(promoted) > 40:
            lines.append(f"- Additional promoted sources are listed in `{result['outputs']['references']}`.")
    else:
        lines.append("No work-cache references had verified storage successors.")
    lines.extend(["", "## Documented Non-Reusable Work Sources", ""])
    non_reusable = [
        row for row in result["references"] if row["classification"] == "DOCUMENTED_NON_REUSABLE_WORK_SOURCE"
    ]
    if non_reusable:
        for row in non_reusable[:40]:
            lines.append(
                f"- `{row['raw_path']}` from `{row['source_file']}:{row['line']}` is documented as non-reusable; "
                "do not treat it as a database preservation dependency."
            )
        if len(non_reusable) > 40:
            lines.append(f"- Additional non-reusable sources are listed in `{result['outputs']['references']}`.")
    else:
        lines.append("No work-cache references were explicitly documented as non-reusable technical sources.")
    lines.extend(["", "## Historical Reuse-Scan Candidates", ""])
    historical = [row for row in result["references"] if row["classification"] == "HISTORICAL_REUSE_SCAN_CANDIDATE"]
    if historical:
        for row in historical[:40]:
            lines.append(
                f"- `{row['raw_path']}` from `{row['source_file']}:{row['line']}` is historical source-screening "
                "evidence, not a current work-cache preservation dependency."
            )
        if len(historical) > 40:
            lines.append(f"- Additional historical candidates are listed in `{result['outputs']['references']}`.")
    else:
        lines.append("No historical reuse-scan work-cache candidates found.")
    lines.extend(["", "## Large Work Files", ""])
    large_files = result["large_files"]
    if large_files:
        for row in large_files[:20]:
            lines.append(
                f"- `{row['review_class']}` `{row['path']}` ({row['size_gb']} GB), "
                f"protected refs: `{row['protected_by_durable_reference_count']}`"
            )
        if len(large_files) > 20:
            lines.append(f"- Additional large files are listed in `{result['outputs']['large_files']}`.")
    else:
        lines.append("No work-cache files met the large-file threshold.")
    lines.extend(["", "## Issues", ""])
    warn_or_error = [issue for issue in result["issues"] if issue["severity"] in {"WARN", "ERROR"}]
    if warn_or_error:
        for issue in warn_or_error:
            lines.append(f"- `{issue['severity']}` `{issue['code']}` `{issue['path']}`: {issue['message']}")
    else:
        lines.append("No WARN or ERROR issues found.")
    lines.extend(
        [
            "",
            "## Report Files",
            "",
            f"- JSON: `{result['outputs']['json']}`",
            f"- References TSV: `{result['outputs']['references']}`",
            f"- Large files TSV: `{result['outputs']['large_files']}`",
            f"- Cleanup candidates TSV: `{result['outputs']['cleanup_candidates']}`",
            f"- Skipped files TSV: `{result['outputs']['skipped_files']}`",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    work_dir = args.work_dir if args.work_dir.is_absolute() else root / args.work_dir
    outdir = args.outdir if args.outdir.is_absolute() else root / args.outdir
    scan_paths = [Path(item) for item in DEFAULT_SCAN_PATHS]
    if args.include_generated:
        scan_paths.extend(Path(item) for item in GENERATED_SCAN_PATHS)
    scan_paths.extend(Path(item) for item in args.scan_path)
    max_bytes = int(args.max_scan_mb * 1024 * 1024)
    threshold_bytes = int(args.large_threshold_gb * 1024**3)

    files, skipped = iter_scan_files(root, scan_paths, max_bytes)
    storage_successors = storage_successor_index(root)
    references = scan_references(root, files, storage_successors)
    protected_paths = sorted(
        {
            Path(str(row["resolved_path"]))
            for row in references
            if row["classification"] == "DURABLE_REFERENCE_PRESENT" and row["resolved_path"]
        }
    )
    large_files = large_file_inventory(work_dir, threshold_bytes, protected_paths)
    candidates = cleanup_candidates(large_files)
    issues = issue_records(references, skipped)
    errors = sum(1 for issue in issues if issue["severity"] == "ERROR")
    warnings = sum(1 for issue in issues if issue["severity"] == "WARN")

    outputs = {
        "json": str(outdir / "work_cache_reference_audit.json"),
        "markdown": str(outdir / "work_cache_reference_audit.md"),
        "references": str(outdir / "work_cache_reference_audit_references.tsv"),
        "large_files": str(outdir / "work_cache_reference_audit_large_files.tsv"),
        "cleanup_candidates": str(outdir / "work_cache_reference_audit_cleanup_candidates.tsv"),
        "skipped_files": str(outdir / "work_cache_reference_audit_skipped_files.tsv"),
    }
    summary = {
        "status": "FAIL" if errors else "PASS",
        "timestamp_utc": now_utc(),
        "root": str(root),
        "work_dir": str(work_dir),
        "work_exists": work_dir.exists(),
        "work_size_gb": format_gb(du_bytes(work_dir)),
        "work_task_dirs": count_task_dirs(work_dir),
        "scanned_files": len(files),
        "skipped_files": len(skipped),
        "reference_count": len(references),
        "durable_reference_present_count": sum(
            1 for row in references if row["classification"] == "DURABLE_REFERENCE_PRESENT"
        ),
        "durable_reference_missing_count": sum(
            1 for row in references if row["classification"] == "DURABLE_REFERENCE_MISSING"
        ),
        "promoted_storage_source_count": sum(
            1 for row in references if row["classification"] == "PROMOTED_STORAGE_SOURCE_PRESENT"
        ),
        "documented_non_reusable_source_count": sum(
            1 for row in references if row["classification"] == "DOCUMENTED_NON_REUSABLE_WORK_SOURCE"
        ),
        "historical_reuse_scan_candidate_count": sum(
            1 for row in references if row["classification"] == "HISTORICAL_REUSE_SCAN_CANDIDATE"
        ),
        "placeholder_count": sum(1 for row in references if row["classification"] == "PLACEHOLDER"),
        "large_threshold_gb": args.large_threshold_gb,
        "large_file_count": len(large_files),
        "cleanup_candidate_count": len(candidates),
        "error_count": errors,
        "warning_count": warnings,
    }
    result = {
        "summary": summary,
        "issues": issues,
        "references": references,
        "large_files": large_files,
        "cleanup_candidates": candidates,
        "skipped_files": skipped,
        "outputs": outputs,
    }

    if not args.no_write:
        outdir.mkdir(parents=True, exist_ok=True)
        Path(outputs["json"]).write_text(json.dumps(result, indent=2) + "\n")
        write_markdown(Path(outputs["markdown"]), result)
        write_tsv(Path(outputs["references"]), references)
        write_tsv(Path(outputs["large_files"]), large_files)
        write_tsv(Path(outputs["cleanup_candidates"]), candidates)
        write_tsv(Path(outputs["skipped_files"]), skipped)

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

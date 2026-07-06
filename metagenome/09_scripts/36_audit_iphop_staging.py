#!/usr/bin/env python3
"""Audit active iPHoP database staging without modifying downloads."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IPHOP_ROOT = Path("/mnt/storage/db/iphop")
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_consolidation"
DEFAULT_PRIOR_MD5_TSV = DEFAULT_OUTDIR / "iphop_completed_split_md5_verification.tsv"
SPLIT_RE = re.compile(r"^(?P<md5>[0-9a-fA-F]{32})\s+(?P<file>iPHoP_db_.+\.tar\.gz\.\d+)$")
COMBINED_RE = re.compile(r"^(?P<md5>[0-9a-fA-F]{32})\s+(?P<file>iPHoP_db_.+\.tar\.gz)$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Summarize iPHoP staging progress under /mnt/storage/db. "
            "This is read-only and does not promote, delete, download, or extract files."
        )
    )
    parser.add_argument("--iphop-root", type=Path, default=DEFAULT_IPHOP_ROOT, help="iPHoP database root.")
    parser.add_argument(
        "--staging-dir",
        type=Path,
        default=None,
        help="Specific iPHoP staging directory. Defaults to the newest directory under <iphop-root>/staging.",
    )
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument(
        "--prior-md5-tsv",
        type=Path,
        default=DEFAULT_PRIOR_MD5_TSV,
        help="Previously recorded completed-split md5 verification TSV.",
    )
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    parser.add_argument("--no-write", action="store_true", help="Run checks without writing report files.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def du_bytes(path: Path) -> int | None:
    if not path.exists() and not path.is_symlink():
        return None
    try:
        result = subprocess.run(["du", "-s", "-B1", str(path)], check=True, text=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    try:
        return int(result.stdout.split()[0])
    except (ValueError, IndexError):
        return None


def gb(size: int | None) -> float | None:
    if size is None:
        return None
    return round(size / (1024**3), 3)


def newest_staging_dir(iphop_root: Path) -> Path | None:
    staging_root = iphop_root / "staging"
    if not staging_root.is_dir():
        return None
    candidates = [path for path in staging_root.iterdir() if path.is_dir()]
    if not candidates:
        return None
    return max(candidates, key=lambda path: path.stat().st_mtime)


def find_manifest(staging_dir: Path | None) -> Path | None:
    if staging_dir is None or not staging_dir.is_dir():
        return None
    candidates = sorted(staging_dir.glob("*.md5"))
    if not candidates:
        return None
    preferred = [path for path in candidates if "iPHoP" in path.name or "iphop" in path.name]
    return preferred[0] if preferred else candidates[0]


def parse_manifest(manifest: Path | None) -> tuple[str | None, str | None, list[dict[str, str]]]:
    combined_file: str | None = None
    combined_md5: str | None = None
    splits: list[dict[str, str]] = []
    if manifest is None or not manifest.is_file():
        return combined_file, combined_md5, splits
    for raw_line in manifest.read_text().splitlines():
        line = raw_line.strip()
        split_match = SPLIT_RE.match(line)
        if split_match:
            splits.append({"file": split_match.group("file"), "md5": split_match.group("md5").lower()})
            continue
        combined_match = COMBINED_RE.match(line)
        if combined_match:
            combined_file = combined_match.group("file")
            combined_md5 = combined_match.group("md5").lower()
    splits.sort(key=lambda row: row["file"])
    return combined_file, combined_md5, splits


def extracted_current_evidence(iphop_root: Path) -> dict[str, object]:
    current_link = iphop_root / "current"
    evidence: dict[str, object] = {
        "current_target_realpath": "",
        "extracted_manifest": "",
        "extracted_manifest_entry_count": 0,
        "extracted_required_markers_present": False,
        "extracted_missing_required_markers": "",
    }
    if not current_link.is_symlink():
        return evidence
    try:
        target = current_link.resolve(strict=True)
    except OSError:
        return evidence
    evidence["current_target_realpath"] = str(target)
    extracted_manifest = target / "md5checkfile.txt"
    if extracted_manifest.is_file():
        evidence["extracted_manifest"] = str(extracted_manifest)
        entry_count = 0
        md5_line = re.compile(r"^[0-9a-fA-F]{32}\s+")
        for line in extracted_manifest.read_text(errors="replace").splitlines():
            if md5_line.match(line.strip()):
                entry_count += 1
        evidence["extracted_manifest_entry_count"] = entry_count
    required = [target / "db", target / "db_infos", extracted_manifest]
    missing = [str(candidate.relative_to(target)) for candidate in required if not candidate.exists()]
    evidence["extracted_required_markers_present"] = not missing
    evidence["extracted_missing_required_markers"] = ",".join(missing)
    return evidence


def prior_md5_status(path: Path) -> dict[str, dict[str, str]]:
    if not path.is_file():
        return {}
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        rows = list(reader)
    status: dict[str, dict[str, str]] = {}
    for row in rows:
        name = row.get("file", "")
        if not name:
            continue
        status[name] = row
    return status


def active_processes(root: Path) -> list[dict[str, str]]:
    try:
        result = subprocess.run(["ps", "-eo", "pid=,etime=,cmd="], check=True, text=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    records: list[dict[str, str]] = []
    root_text = str(root)
    current_pid = os.getpid()
    for line in result.stdout.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        pid, elapsed, command = parts
        try:
            if int(pid) == current_pid:
                continue
        except ValueError:
            continue
        if root_text not in command:
            continue
        records.append({"pid": pid, "elapsed": elapsed, "command": " ".join(command.split())})
    return records


def split_inventory(
    staging_dir: Path | None,
    splits: list[dict[str, str]],
    prior_status: dict[str, dict[str, str]],
) -> tuple[list[dict[str, object]], int | None]:
    present_sizes: list[int] = []
    observed: dict[str, Path] = {}
    if staging_dir is not None and staging_dir.is_dir():
        for path in staging_dir.glob("iPHoP_db_*.tar.gz.*"):
            if path.is_file():
                observed[path.name] = path
                present_sizes.append(path.stat().st_size)

    reference_size = None
    large_sizes = [size for size in present_sizes if size >= 1024**3]
    if large_sizes:
        reference_size = max(set(large_sizes), key=large_sizes.count)

    records: list[dict[str, object]] = []
    for index, split in enumerate(splits):
        name = split["file"]
        path = observed.get(name)
        size = path.stat().st_size if path else None
        prior = prior_status.get(name, {})
        md5_status = prior.get("md5_status", "")
        prior_result = prior.get("result", "")
        if path is None:
            file_state = "MISSING"
        elif reference_size is not None and size == reference_size:
            file_state = "REFERENCE_SIZE_PRESENT"
        elif size and reference_size is not None and size < reference_size:
            file_state = "PARTIAL_OR_SMALLER_THAN_REFERENCE"
        else:
            file_state = "PRESENT_SIZE_UNKNOWN"
        records.append(
            {
                "index": index,
                "file": name,
                "path": str(path) if path else "",
                "size_bytes": size if size is not None else "",
                "size_gb": gb(size) if size is not None else "",
                "manifest_md5": split["md5"],
                "file_state": file_state,
                "prior_md5_result": prior_result,
                "prior_md5_status": md5_status,
                "prior_md5_observed_utc": prior.get("observed_utc", ""),
            }
        )
    return records, reference_size


def summarize(args: argparse.Namespace) -> dict[str, object]:
    timestamp = now_utc()
    iphop_root = args.iphop_root
    staging_dir = args.staging_dir or newest_staging_dir(iphop_root)
    manifest = find_manifest(staging_dir)
    combined_file, combined_md5, splits = parse_manifest(manifest)
    prior = prior_md5_status(args.prior_md5_tsv)
    records, reference_size = split_inventory(staging_dir, splits, prior)
    processes = active_processes(iphop_root)
    current_link = iphop_root / "current"
    current_evidence = extracted_current_evidence(iphop_root)
    current_target = ""
    if current_link.is_symlink():
        try:
            current_target = os.readlink(current_link)
        except OSError:
            current_target = "UNREADABLE_SYMLINK"

    present = [row for row in records if row["file_state"] != "MISSING"]
    missing = [row for row in records if row["file_state"] == "MISSING"]
    partial = [row for row in records if row["file_state"] == "PARTIAL_OR_SMALLER_THAN_REFERENCE"]
    reference_present = [row for row in records if row["file_state"] == "REFERENCE_SIZE_PRESENT"]
    prior_ok = [row for row in records if row["prior_md5_status"] == "OK"]
    completed_unverified = [row for row in reference_present if row["prior_md5_status"] != "OK"]
    missing_files = [str(row["file"]) for row in missing]
    partial_files = [str(row["file"]) for row in partial]
    completed_unverified_files = [str(row["file"]) for row in completed_unverified]

    if not iphop_root.exists():
        status = "NOT_FOUND"
        use_state = "NOT_AVAILABLE"
        next_action = "No iPHoP root exists at the requested path; do not configure iPHoP for workspace analysis."
    elif not splits:
        if current_evidence["extracted_required_markers_present"]:
            status = "EXTERNAL_CURRENT_PRESENT_REVIEW_REQUIRED"
            use_state = "EXTERNAL_CURRENT_PRESENT_NOT_SELECTED"
            next_action = (
                "The external iPHoP current tree has extracted database markers and a file-level md5 manifest, "
                "but this metagenome workspace has not selected iPHoP for a route. Keep it documented as an "
                "external do-not-use asset unless a project blueprint or validation plan promotes it with source, "
                "reuse, checksum, biological reason, and limitations."
            )
        else:
            status = "REVIEW_REQUIRED"
            use_state = "DO_NOT_USE_MANIFEST_OR_EXTRACTED_MARKERS_MISSING"
            next_action = (
                "Find or record the iPHoP split checksum manifest, or confirm the extracted current tree has "
                "db/, db_infos/, and md5checkfile.txt before classifying this asset as staged."
            )
    elif completed_unverified:
        status = "REVIEW_REQUIRED"
        use_state = "DO_NOT_USE_COMPLETED_SPLITS_NEED_MD5_RECORD"
        next_action = (
            "Verify the reference-size split archive(s) without prior md5 OK evidence, append the result to the "
            "iPHoP split verification TSV, then rerun this audit. The database still must not be used until staging, "
            "final extraction/integrity checks, source/reuse review, and any intentional promotion are complete."
        )
    elif missing or partial or processes:
        status = "REVIEW_REQUIRED"
        use_state = "DO_NOT_USE_INCOMPLETE_OR_ACTIVE_STAGING"
        next_action = (
            "Wait for the next split archive to reach reference size, rerun this audit, then verify only newly "
            "completed splits before final extraction/integrity checks and any workspace promotion."
        )
    elif current_link.is_symlink():
        status = "REVIEW_REQUIRED"
        use_state = "CURRENT_LINK_PRESENT_BUT_PROMOTION_REVIEW_REQUIRED"
        next_action = (
            "Review source, reuse terms, checksums, and biological need before adding iPHoP to the shared database "
            "manifest or a project blueprint."
        )
    else:
        status = "REVIEW_REQUIRED"
        use_state = "SPLITS_PRESENT_BUT_NOT_PROMOTED"
        next_action = (
            "Verify checksums/final extraction and create an intentional promotion record only if a viral/phage "
            "host-prediction route needs iPHoP."
        )

    summary = {
        "status": status,
        "timestamp_utc": timestamp,
        "iphop_root": str(iphop_root),
        "iphop_root_exists": iphop_root.exists(),
        "iphop_root_size_gb": gb(du_bytes(iphop_root)),
        "staging_dir": str(staging_dir) if staging_dir else "",
        "staging_dir_size_gb": gb(du_bytes(staging_dir)) if staging_dir else None,
        "manifest": str(manifest) if manifest else "",
        "combined_archive_file": combined_file or "",
        "combined_archive_md5": combined_md5 or "",
        "expected_split_count": len(splits),
        "present_split_count": len(present),
        "missing_split_count": len(missing),
        "missing_split_files": ",".join(missing_files),
        "partial_or_smaller_split_count": len(partial),
        "partial_or_smaller_split_files": ",".join(partial_files),
        "reference_size_present_split_count": len(reference_present),
        "completed_unverified_split_count": len(completed_unverified),
        "completed_unverified_split_files": ",".join(completed_unverified_files),
        "prior_md5_ok_count": len(prior_ok),
        "reference_split_size_bytes": reference_size,
        "reference_split_size_gb": gb(reference_size),
        "current_symlink_present": current_link.is_symlink(),
        "current_symlink_target": current_target,
        **current_evidence,
        "active_process_count": len(processes),
        "use_state": use_state,
        "safe_to_use_for_workspace_analysis": False,
        "safe_to_cleanup": False,
        "next_action": next_action,
        "outputs": {
            "json": str(args.outdir / "iphop_staging_audit.json"),
            "markdown": str(args.outdir / "iphop_staging_audit.md"),
            "split_inventory": str(args.outdir / "iphop_staging_split_inventory.tsv"),
        },
    }
    return {"summary": summary, "splits": records, "active_processes": processes}


def write_outputs(payload: dict[str, object], outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    summary = payload["summary"]
    splits = payload["splits"]
    processes = payload["active_processes"]

    (outdir / "iphop_staging_audit.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")

    split_path = outdir / "iphop_staging_split_inventory.tsv"
    split_fields = [
        "index",
        "file",
        "path",
        "size_bytes",
        "size_gb",
        "manifest_md5",
        "file_state",
        "prior_md5_result",
        "prior_md5_status",
        "prior_md5_observed_utc",
    ]
    with split_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=split_fields, delimiter="\t")
        writer.writeheader()
        writer.writerows(splits)

    lines = [
        "# iPHoP Staging Audit",
        "",
        "Read-only status for the external iPHoP database staging tree. This report does not promote, delete, download, or extract files.",
        "",
        "## Summary",
        "",
        f"- Status: `{summary['status']}`",
        f"- Use state: `{summary['use_state']}`",
        f"- iPHoP root: `{summary['iphop_root']}`",
        f"- Root size: `{summary['iphop_root_size_gb']} GiB`",
        f"- Staging directory: `{summary['staging_dir']}`",
        f"- Staging size: `{summary['staging_dir_size_gb']} GiB`",
        f"- Manifest: `{summary['manifest']}`",
        f"- Expected split archives: `{summary['expected_split_count']}`",
        f"- Present split archives: `{summary['present_split_count']}`",
        f"- Missing split archives: `{summary['missing_split_count']}`",
        f"- Missing split files: `{summary['missing_split_files']}`",
        f"- Partial or smaller-than-reference split archives: `{summary['partial_or_smaller_split_count']}`",
        f"- Partial or smaller-than-reference split files: `{summary['partial_or_smaller_split_files']}`",
        f"- Reference-size present split archives: `{summary['reference_size_present_split_count']}`",
        f"- Completed but not md5-recorded split archives: `{summary['completed_unverified_split_count']}`",
        f"- Completed but not md5-recorded split files: `{summary['completed_unverified_split_files']}`",
        f"- Prior md5 OK split archives: `{summary['prior_md5_ok_count']}`",
        f"- Reference split size: `{summary['reference_split_size_gb']} GiB`",
        f"- `/current` symlink present: `{summary['current_symlink_present']}`",
        f"- `/current` symlink target: `{summary['current_symlink_target']}`",
        f"- `/current` real path: `{summary['current_target_realpath']}`",
        f"- Extracted manifest: `{summary['extracted_manifest']}`",
        f"- Extracted manifest entries: `{summary['extracted_manifest_entry_count']}`",
        f"- Extracted required markers present: `{summary['extracted_required_markers_present']}`",
        f"- Extracted missing required markers: `{summary['extracted_missing_required_markers']}`",
        f"- Active process count: `{summary['active_process_count']}`",
        f"- Safe to use for workspace analysis: `{summary['safe_to_use_for_workspace_analysis']}`",
        f"- Safe to cleanup: `{summary['safe_to_cleanup']}`",
        "",
        "## Next Action",
        "",
        str(summary["next_action"]),
        "",
        "## Active Processes",
        "",
    ]
    if processes:
        lines.extend(["| PID | Elapsed | Command |", "| --- | --- | --- |"])
        for process in processes:
            command = str(process["command"]).replace("|", "\\|")
            lines.append(f"| `{process['pid']}` | `{process['elapsed']}` | `{command}` |")
    else:
        lines.append("No active iPHoP or iPHoP-root processes were observed.")
    lines.extend(
        [
            "",
            "## Split Inventory",
            "",
            f"Machine-readable split inventory: `{summary['outputs']['split_inventory']}`",
            "",
        ]
    )
    (outdir / "iphop_staging_audit.md").write_text("\n".join(lines) + "\n")


def main() -> int:
    args = parse_args()
    payload = summarize(args)
    if not args.no_write:
        write_outputs(payload, args.outdir)
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

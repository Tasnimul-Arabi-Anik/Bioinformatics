#!/usr/bin/env python3
"""Prepare a bounded CAMI2 mouse-gut raw-read subset for nf-core/mag.

The CAMI2 toy mouse-gut benchmark exposes short-read archives through the
publisso FRL data service. This helper records exact URLs and sizes, optionally
downloads selected read archives, extracts the FASTQ files needed by nf-core/mag,
and writes a conservative command for an assembly/binning-focused first run.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = "cami2_toy_mouse_gut"
REGISTRY = ROOT / "01_metadata" / "_mag_biological_validation" / "mag_candidate_registry.tsv"
REPORT_DIR = ROOT / "08_reports" / "mag_biological_validation"
INPUT_DIR = ROOT / "07_results" / "_mag_biological_validation" / PROJECT_ID / "input"
RAW_ARCHIVE_DIR = INPUT_DIR / "raw_archives"
RAW_READ_DIR = INPUT_DIR / "raw_reads"
SHEET_DIR = ROOT / "02_samplesheets" / "_mag_biological_validation" / PROJECT_ID
RUN_DIR = ROOT / "06_runs" / "_mag_biological_validation" / PROJECT_ID / "mag"
SAMPLESHEET = SHEET_DIR / "mag_samplesheet.csv"
RAW_MANIFEST = INPUT_DIR / "cami2_toy_mouse_gut_raw_read_manifest.tsv"
RAW_SUMMARY_JSON = REPORT_DIR / "cami2_toy_mouse_gut_raw_read_plan.json"
RAW_SUMMARY_MD = REPORT_DIR / "cami2_toy_mouse_gut_raw_read_plan.md"
RUN_COMMAND = RUN_DIR / "run_001_command.sh"
FRL_BASE = "https://frl.publisso.de/data/frl:6421672/dataset"
FRL_DATASET_PAGE = "https://frl.publisso.de/data/frl:6421672/"
CAMI_DATASET_PAGE = "https://cami-challenge.org/datasets/toy-mouse-gut/"
USER_AGENT = "metagenome-workspace-cami2-raw-prep/1.0"
DEFAULT_SAMPLES = "0,1,2,5,6,7,8,9"
MAG_VERSION_FALLBACK = "5.4.2"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Plan and optionally download/extract CAMI2 toy mouse-gut raw reads "
            "for a bounded nf-core/mag biological-validation run."
        )
    )
    parser.add_argument("--plan", action="store_true", help="Plan only. This is the default if no action flag is used.")
    parser.add_argument("--samples", default=DEFAULT_SAMPLES, help="Sample selection, for example 0,1,2,5,6,7,8,9 or 10-15.")
    parser.add_argument("--download-reads", action="store_true", help="Download selected CAMI2 read tar archives.")
    parser.add_argument("--extract-reads", action="store_true", help="Extract anonymous_reads.fq.gz from downloaded archives.")
    parser.add_argument("--write-samplesheet", action="store_true", help="Write the nf-core/mag samplesheet and command script.")
    parser.add_argument("--update-registry", action="store_true", help="Update the CAMI2 row in the MAG candidate registry.")
    parser.add_argument("--force", action="store_true", help="Redownload existing archives or overwrite generated command/samplesheet files.")
    parser.add_argument("--max-workspace-gb", type=float, default=500.0, help="Hard workspace cap in GB.")
    parser.add_argument(
        "--max-projected-workspace-gb",
        type=float,
        default=450.0,
        help="Refuse new downloads/extractions if projected workspace usage exceeds this GB value.",
    )
    parser.add_argument("--timeout", type=int, default=300, help="Network timeout in seconds for each request.")
    parser.add_argument("--retries", type=int, default=3, help="Network retries per archive or HEAD request.")
    parser.add_argument("--download-workers", type=int, default=1, help="Parallel raw-archive downloads, default: 1. Use a small value such as 2 or 3 for slow networks.")
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    return parser.parse_args()


def parse_samples(value: str) -> list[int]:
    samples: set[int] = set()
    for part in value.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            start_text, end_text = token.split("-", 1)
            start = int(start_text)
            end = int(end_text)
            if start > end:
                raise SystemExit(f"Invalid sample range: {token}")
            samples.update(range(start, end + 1))
        else:
            samples.add(int(token))
    ordered = sorted(samples)
    for sample in ordered:
        if sample < 0 or sample > 63:
            raise SystemExit(f"CAMI2 toy mouse-gut sample must be between 0 and 63: {sample}")
    if not ordered:
        raise SystemExit("No samples selected")
    return ordered


def pipeline_version() -> str:
    env_path = ROOT / "05_configs" / "pipeline_versions.env"
    if not env_path.exists():
        return MAG_VERSION_FALLBACK
    for line in env_path.read_text().splitlines():
        if line.startswith("MAG_VERSION="):
            value = line.split("=", 1)[1].strip()
            return value or MAG_VERSION_FALLBACK
    return MAG_VERSION_FALLBACK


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


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_url_with_retries(request: urllib.request.Request, timeout: int, retries: int) -> urllib.response.addinfourl:
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            return urllib.request.urlopen(request, timeout=timeout)
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            if attempt < retries:
                time.sleep(min(30, attempt * 5))
    raise RuntimeError(f"Request failed after {retries} attempts: {request.full_url}: {last_error}")


def head_size(url: str, timeout: int, retries: int) -> int:
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    with read_url_with_retries(request, timeout=timeout, retries=retries) as response:
        length = response.headers.get("Content-Length")
        if not length:
            raise RuntimeError(f"Missing Content-Length for {url}")
        return int(length)


def archive_name(sample: int) -> str:
    return f"2017.12.29_11.37.26_sample_{sample}_reads.tar"


def archive_url(sample: int) -> str:
    return f"{FRL_BASE}/{archive_name(sample)}"


def selected_entries(samples: list[int], timeout: int, retries: int) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for sample in samples:
        name = archive_name(sample)
        url = archive_url(sample)
        expected_bytes = head_size(url, timeout=timeout, retries=retries)
        archive_path = RAW_ARCHIVE_DIR / name
        fastq_path = RAW_READ_DIR / f"sample_{sample}" / "anonymous_reads.fq.gz"
        rows.append(
            {
                "sample": f"CAMI2MG{sample:02d}",
                "sample_index": sample,
                "group": "cami2_toy_mouse_gut",
                "read_archive_url": url,
                "read_archive_path": str(archive_path),
                "read_archive_bytes": expected_bytes,
                "read_archive_gb": round(expected_bytes / (1024**3), 3),
                "read_archive_exists": archive_path.exists(),
                "read_archive_local_bytes": archive_path.stat().st_size if archive_path.exists() else 0,
                "read_archive_sha256": sha256(archive_path) if archive_path.exists() else "",
                "fastq_path": str(fastq_path),
                "fastq_exists": fastq_path.exists(),
                "fastq_bytes": fastq_path.stat().st_size if fastq_path.exists() else 0,
                "fastq_sha256": sha256(fastq_path) if fastq_path.exists() else "",
            }
        )
    return rows


def projected_new_bytes(rows: list[dict[str, object]], download: bool, extract: bool) -> int:
    new_bytes = 0
    for row in rows:
        archive_path = Path(str(row["read_archive_path"]))
        fastq_path = Path(str(row["fastq_path"]))
        expected = int(row["read_archive_bytes"])
        if download and not archive_path.exists():
            new_bytes += expected
        if extract and not fastq_path.exists():
            # The extracted FASTQ is a gzipped file stored inside an uncompressed tar.
            # Use the archive size as a conservative upper bound.
            new_bytes += expected
    return new_bytes


def check_disk_gate(summary: dict[str, object], args: argparse.Namespace) -> None:
    workspace_before = float(summary["workspace_gb_before"])
    projected_workspace = float(summary["projected_workspace_gb"])
    if workspace_before >= args.max_workspace_gb:
        raise SystemExit(
            f"Workspace is already {workspace_before} GB, at or above hard cap {args.max_workspace_gb} GB"
        )
    if projected_workspace > args.max_projected_workspace_gb:
        raise SystemExit(
            f"Projected workspace use {projected_workspace} GB exceeds stop gate "
            f"{args.max_projected_workspace_gb} GB"
        )


def download_archive(row: dict[str, object], timeout: int, retries: int, force: bool) -> None:
    destination = Path(str(row["read_archive_path"]))
    expected = int(row["read_archive_bytes"])
    if destination.exists() and not force:
        actual = destination.stat().st_size
        if actual != expected:
            raise RuntimeError(f"Existing archive has wrong size: {destination} ({actual} != {expected})")
        print(f"Archive exists, skipping: {destination}", flush=True)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    if force and tmp.exists():
        tmp.unlink()
    existing = tmp.stat().st_size if tmp.exists() else 0
    if existing > expected:
        raise RuntimeError(f"Partial archive is larger than expected: {tmp} ({existing} > {expected})")
    if existing == expected:
        tmp.replace(destination)
        print(f"Archive partial completed previously, finalized: {destination}", flush=True)
        return

    headers = {"User-Agent": USER_AGENT}
    if existing:
        headers["Range"] = f"bytes={existing}-"
    request = urllib.request.Request(str(row["read_archive_url"]), headers=headers)
    print(f"Downloading {row['sample']} from {row['read_archive_url']}", flush=True)
    if existing:
        print(f"  Resuming from {round(existing / (1024**3), 3)} GiB", flush=True)
    with read_url_with_retries(request, timeout=timeout, retries=retries) as response:
        status = getattr(response, "status", response.getcode())
        mode = "ab" if existing and status == 206 else "wb"
        copied = existing if mode == "ab" else 0
        if existing and status != 206:
            print("  Server did not honor Range request; restarting this archive", flush=True)
        next_notice = ((copied // (1024**3)) + 1) * (1024**3)
        with tmp.open(mode) as handle:
            while True:
                chunk = response.read(8 * 1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
                copied += len(chunk)
                if copied >= next_notice:
                    print(f"  {row['sample']}: {round(copied / (1024**3), 2)} GiB downloaded", flush=True)
                    next_notice += 1024**3
    actual = tmp.stat().st_size
    if actual != expected:
        raise RuntimeError(f"Downloaded archive has wrong size: {tmp} ({actual} != {expected})")
    tmp.replace(destination)


def extract_fastq(row: dict[str, object], force: bool) -> None:
    archive = Path(str(row["read_archive_path"]))
    destination = Path(str(row["fastq_path"]))
    if not archive.exists():
        raise RuntimeError(f"Archive is required before extraction: {archive}")
    if destination.exists() and not force:
        print(f"FASTQ exists, skipping: {destination}", flush=True)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    if tmp.exists():
        tmp.unlink()
    with tarfile.open(archive, "r") as tar:
        members = [member for member in tar.getmembers() if member.isfile() and member.name.endswith("/reads/anonymous_reads.fq.gz")]
        if not members:
            members = [member for member in tar.getmembers() if member.isfile() and member.name.endswith("anonymous_reads.fq.gz")]
        if len(members) != 1:
            raise RuntimeError(f"Expected exactly one anonymous_reads.fq.gz in {archive}, found {len(members)}")
        source = tar.extractfile(members[0])
        if source is None:
            raise RuntimeError(f"Could not open FASTQ member in {archive}: {members[0].name}")
        with source, tmp.open("wb") as handle:
            shutil.copyfileobj(source, handle, length=8 * 1024 * 1024)
    tmp.replace(destination)
    if destination.stat().st_size == 0:
        raise RuntimeError(f"Extracted FASTQ is empty: {destination}")


def refresh_local_metadata(rows: list[dict[str, object]]) -> None:
    for row in rows:
        archive_path = Path(str(row["read_archive_path"]))
        fastq_path = Path(str(row["fastq_path"]))
        row["read_archive_exists"] = archive_path.exists()
        row["read_archive_local_bytes"] = archive_path.stat().st_size if archive_path.exists() else 0
        row["read_archive_sha256"] = sha256(archive_path) if archive_path.exists() else ""
        row["fastq_exists"] = fastq_path.exists()
        row["fastq_bytes"] = fastq_path.stat().st_size if fastq_path.exists() else 0
        row["fastq_sha256"] = sha256(fastq_path) if fastq_path.exists() else ""


def write_tsv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def write_samplesheet(rows: list[dict[str, object]], force: bool) -> bool:
    missing = [str(row["fastq_path"]) for row in rows if not Path(str(row["fastq_path"])).exists()]
    if missing:
        raise RuntimeError("Cannot write samplesheet until all selected FASTQs exist:\n" + "\n".join(missing))
    if SAMPLESHEET.exists() and not force:
        print(f"Samplesheet exists, leaving unchanged: {SAMPLESHEET}", flush=True)
        return False
    SAMPLESHEET.parent.mkdir(parents=True, exist_ok=True)
    with SAMPLESHEET.open("w", newline="") as handle:
        fields = ["sample", "group", "short_reads_1", "short_reads_2", "long_reads", "short_reads_platform", "long_reads_platform"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "sample": row["sample"],
                    "group": row["group"],
                    "short_reads_1": row["fastq_path"],
                    "short_reads_2": "",
                    "long_reads": "",
                    "short_reads_platform": "ILLUMINA",
                    "long_reads_platform": "",
                }
            )
    return True


def write_command(force: bool) -> bool:
    if RUN_COMMAND.exists() and not force:
        print(f"Run command exists, leaving unchanged: {RUN_COMMAND}", flush=True)
        return False
    RUN_COMMAND.parent.mkdir(parents=True, exist_ok=True)
    version = pipeline_version()
    outdir = ROOT / "07_results" / "_mag_biological_validation" / PROJECT_ID / "mag" / "run_001"
    text = f"""#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${{BASH_SOURCE[0]}}")/../../.." && pwd)"

bash "$ROOT/09_scripts/run_mag.sh" \\
  --samplesheet "$ROOT/{SAMPLESHEET.relative_to(ROOT)}" \\
  --outdir "$ROOT/{outdir.relative_to(ROOT)}" \\
  --pipeline-version {version} \\
  -- \\
  --single_end true \\
  --skip_maxbin2 true \\
  --skip_gtdbtk true \\
  --run_busco false \\
  --run_checkm false \\
  --run_checkm2 false
"""
    RUN_COMMAND.write_text(text)
    RUN_COMMAND.chmod(0o755)
    return True


def update_registry(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    if not REGISTRY.exists():
        raise RuntimeError(f"Registry not found: {REGISTRY}")
    with REGISTRY.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fields = reader.fieldnames or []
        records = [dict(row) for row in reader]
    all_fastqs = all(Path(str(row["fastq_path"])).exists() for row in rows)
    status = "RUNNABLE" if all_fastqs and SAMPLESHEET.exists() else "NEEDS_RAW_READ_URLS"
    sample_span = f"{min(int(row['sample_index']) for row in rows)}-{max(int(row['sample_index']) for row in rows)}"
    selected_archive_gb = sum(int(row["read_archive_bytes"]) for row in rows) / (1024**3)
    for record in records:
        if record.get("candidate_id") != PROJECT_ID:
            continue
        record["status"] = status
        record["source_url"] = FRL_DATASET_PAGE
        record["estimated_download_gb"] = f"{selected_archive_gb:.3f}"
        record["expected_disk_gb"] = f"{float(summary['selected_projected_disk_gb']):.3f}"
        record["run_count"] = f"Selected short-read samples {sample_span}; {len(rows)} single-end read archives"
        record["truth_set_or_claim"] = "CAMI2 mouse-gut known simulated community with gold-standard binning and reference assemblies"
        record["expected_outputs"] = "nf-core/mag assembly and binning outputs compared against CAMI2 benchmark artifacts; taxonomy/QC databases deferred for first bounded run"
        record["selection_decision"] = "Prepare bounded raw-read subset for assembly/binning validation under the workspace disk cap."
        record["next_action"] = (
            f"Run {RUN_COMMAND.relative_to(ROOT)}"
            if status == "RUNNABLE"
            else "Download and extract selected FRL read archives, then write the nf-core/mag samplesheet."
        )
        record["notes"] = (
            "Raw-read FRL URLs resolved and recorded. First run intentionally skips GTDB-Tk, BUSCO, CheckM, "
            "CheckM2, and MaxBin2 to avoid large taxonomy/QC database downloads and a known MaxBin2 compatibility issue."
        )
    tmp = REGISTRY.with_suffix(REGISTRY.suffix + ".tmp")
    with tmp.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        for record in records:
            writer.writerow({field: record.get(field, "") for field in fields})
    tmp.replace(REGISTRY)


def write_reports(rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_SUMMARY_JSON.write_text(json.dumps({"summary": summary, "records": rows}, indent=2) + "\n")
    with RAW_SUMMARY_MD.open("w") as handle:
        handle.write("# CAMI2 Toy Mouse-Gut Raw-Read Preparation\n\n")
        handle.write(f"Status: `{summary['status']}`\n\n")
        handle.write(f"Selected samples: `{summary['samples']}`\n\n")
        handle.write(f"Workspace before: `{summary['workspace_gb_before']} GB`\n\n")
        handle.write(f"Projected workspace after selected actions: `{summary['projected_workspace_gb']} GB`\n\n")
        handle.write(f"Selected archive size: `{summary['selected_archive_gb']} GB`\n\n")
        handle.write(f"Selected projected disk for archives plus extracted FASTQs: `{summary['selected_projected_disk_gb']} GB`\n\n")
        handle.write(f"Raw manifest: `{RAW_MANIFEST.relative_to(ROOT)}`\n\n")
        handle.write(f"Samplesheet: `{SAMPLESHEET.relative_to(ROOT)}`\n\n")
        handle.write(f"Run command: `{RUN_COMMAND.relative_to(ROOT)}`\n\n")
        handle.write("## Biological Scope\n\n")
        handle.write(
            "This prepares a bounded CAMI2 simulated mouse-gut subset for assembly/binning-focused MAG validation. "
            "The first nf-core/mag run intentionally avoids large taxonomy and MAG-QC databases; biological scoring "
            "must use the recorded CAMI truth-set artifacts after pipeline execution.\n\n"
        )
        handle.write("## Sources\n\n")
        handle.write(f"- CAMI dataset page: {CAMI_DATASET_PAGE}\n")
        handle.write(f"- FRL raw dataset directory: {FRL_DATASET_PAGE}\n")
        handle.write("\n## Selected Reads\n\n")
        handle.write("| Sample | Archive GiB | Archive exists | FASTQ exists |\n")
        handle.write("| --- | ---: | --- | --- |\n")
        for row in rows:
            handle.write(
                f"| {row['sample']} | {row['read_archive_gb']} | {row['read_archive_exists']} | {row['fastq_exists']} |\n"
            )


def main() -> int:
    args = parse_args()
    action_requested = args.download_reads or args.extract_reads or args.write_samplesheet
    samples = parse_samples(args.samples)
    for directory in [REPORT_DIR, INPUT_DIR, RAW_ARCHIVE_DIR, RAW_READ_DIR, SHEET_DIR, RUN_DIR]:
        directory.mkdir(parents=True, exist_ok=True)

    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = selected_entries(samples, timeout=args.timeout, retries=args.retries)
    selected_archive_bytes = sum(int(row["read_archive_bytes"]) for row in rows)
    selected_projected_disk_bytes = selected_archive_bytes * 2
    new_bytes = projected_new_bytes(rows, download=args.download_reads, extract=args.extract_reads)
    workspace_before = workspace_usage_gb(ROOT)
    projected_workspace = round(workspace_before + new_bytes / (1024**3), 3)
    summary: dict[str, object] = {
        "status": "PLAN",
        "started_utc": started,
        "finished_utc": "",
        "project_id": PROJECT_ID,
        "samples": args.samples,
        "sample_count": len(rows),
        "workspace_gb_before": workspace_before,
        "workspace_cap_gb": args.max_workspace_gb,
        "projected_workspace_gb": projected_workspace,
        "projected_workspace_stop_gate_gb": args.max_projected_workspace_gb,
        "selected_archive_gb": round(selected_archive_bytes / (1024**3), 3),
        "selected_projected_disk_gb": round(selected_projected_disk_bytes / (1024**3), 3),
        "new_bytes_for_requested_actions": new_bytes,
        "new_gb_for_requested_actions": round(new_bytes / (1024**3), 3),
        "download_reads": args.download_reads,
        "download_workers": args.download_workers,
        "extract_reads": args.extract_reads,
        "write_samplesheet": args.write_samplesheet,
        "raw_manifest": str(RAW_MANIFEST),
        "samplesheet": str(SAMPLESHEET),
        "run_command": str(RUN_COMMAND),
        "source_dataset_page": CAMI_DATASET_PAGE,
        "source_raw_directory": FRL_DATASET_PAGE,
    }
    if action_requested:
        check_disk_gate(summary, args)

    manifest_fields = [
        "sample",
        "sample_index",
        "group",
        "read_archive_url",
        "read_archive_path",
        "read_archive_bytes",
        "read_archive_gb",
        "read_archive_exists",
        "read_archive_local_bytes",
        "read_archive_sha256",
        "fastq_path",
        "fastq_exists",
        "fastq_bytes",
        "fastq_sha256",
    ]
    write_tsv(RAW_MANIFEST, rows, manifest_fields)

    try:
        if args.download_reads:
            workers = max(1, args.download_workers)
            if workers == 1 or len(rows) == 1:
                for row in rows:
                    download_archive(row, timeout=args.timeout, retries=args.retries, force=args.force)
            else:
                print(f"Downloading with {workers} parallel workers", flush=True)
                with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
                    futures = [
                        executor.submit(download_archive, row, args.timeout, args.retries, args.force)
                        for row in rows
                    ]
                    for future in concurrent.futures.as_completed(futures):
                        future.result()
            refresh_local_metadata(rows)
            write_tsv(RAW_MANIFEST, rows, manifest_fields)
        if args.extract_reads:
            for row in rows:
                extract_fastq(row, force=args.force)
            refresh_local_metadata(rows)
            write_tsv(RAW_MANIFEST, rows, manifest_fields)
        if args.write_samplesheet:
            samplesheet_written = write_samplesheet(rows, force=args.force)
            command_written = write_command(force=args.force)
            summary["samplesheet_written"] = samplesheet_written
            summary["command_written"] = command_written
    except Exception as error:
        summary["status"] = "FAIL"
        summary["error"] = str(error)
        summary["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        write_reports(rows, summary)
        if args.json:
            print(json.dumps(summary, indent=2))
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    refresh_local_metadata(rows)
    summary["archives_present"] = sum(1 for row in rows if row["read_archive_exists"])
    summary["fastqs_present"] = sum(1 for row in rows if row["fastq_exists"])
    summary["workspace_gb_after"] = workspace_usage_gb(ROOT)
    summary["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if action_requested and summary["fastqs_present"] == len(rows) and SAMPLESHEET.exists():
        summary["status"] = "RUNNABLE"
    elif action_requested:
        summary["status"] = "PARTIAL"
    else:
        summary["status"] = "PLAN"

    write_tsv(RAW_MANIFEST, rows, manifest_fields)
    if args.update_registry:
        update_registry(rows, summary)
    write_reports(rows, summary)

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"Status: {summary['status']}")
        print(f"Selected archive size: {summary['selected_archive_gb']} GB")
        print(f"Projected workspace after requested actions: {summary['projected_workspace_gb']} GB")
        print(f"Manifest: {RAW_MANIFEST}")
        print(f"Samplesheet: {SAMPLESHEET}")
        print(f"Run command: {RUN_COMMAND}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

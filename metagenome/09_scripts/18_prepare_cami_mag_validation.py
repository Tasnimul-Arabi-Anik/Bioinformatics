#!/usr/bin/env python3
"""Prepare CAMI2 toy mouse-gut data for MAG biological validation.

This script performs source discovery and optional download of public CAMI
benchmark artifacts. It does not fabricate raw-read URLs: nf-core/mag execution
is blocked until exact FASTQ locations are available.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = "cami2_toy_mouse_gut"
REGISTRY = ROOT / "01_metadata" / "_mag_biological_validation" / "mag_candidate_registry.tsv"
REPORT_DIR = ROOT / "08_reports" / "mag_biological_validation"
INPUT_DIR = ROOT / "07_results" / "_mag_biological_validation" / PROJECT_ID / "input"
RUN_DIR = ROOT / "06_runs" / "_mag_biological_validation" / PROJECT_ID / "mag"
SHEET_DIR = ROOT / "02_samplesheets" / "_mag_biological_validation" / PROJECT_ID
GITHUB_RAW_BASE = "https://raw.githubusercontent.com/CAMI-challenge/data/master/CAMI2/toy/mouse_gut"
GITHUB_TREE = "https://github.com/CAMI-challenge/data/tree/master/CAMI2/toy/mouse_gut"
ZENODO_API = "https://zenodo.org/api/records"
USER_AGENT = "metagenome-workspace-cami-audit/1.0"


GITHUB_MANIFESTS = [
    "description.txt",
    "assembly.tsv",
    "genome_binning.tsv",
    "taxonomic_binning.tsv",
    "taxonomic_profiling.tsv",
]

ZENODO_RECORDS = [
    {
        "record_id": "3629567",
        "kind": "metadata",
        "purpose": "Biobox YAML file for CAMI2 mouse-gut samples 0-63",
    },
    {
        "record_id": "3632511",
        "kind": "truth",
        "purpose": "Gold-standard genome and taxonomic binning of the gold-standard pooled assembly",
    },
    {
        "record_id": "3667475",
        "kind": "truth",
        "purpose": "Average genome coverage across short-read samples",
    },
    {
        "record_id": "3663885",
        "kind": "reference_assembly",
        "purpose": "MEGAHIT assemblies for short-read samples 0-9",
    },
    {
        "record_id": "3664090",
        "kind": "reference_assembly",
        "purpose": "metaSPAdes assembly for short-read samples 0-9",
    },
    {
        "record_id": "3629588",
        "kind": "reference_binning",
        "purpose": "MaxBin2 binning against the gold-standard pooled assembly",
    },
    {
        "record_id": "3629590",
        "kind": "reference_binning",
        "purpose": "MetaBAT2 binning against the gold-standard pooled assembly",
    },
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Resolve CAMI2 toy mouse-gut benchmark metadata and optionally download "
            "public benchmark artifacts for MAG biological validation."
        )
    )
    parser.add_argument("--plan", action="store_true", help="Plan only. This is the default when no download flag is used.")
    parser.add_argument("--download-artifacts", action="store_true", help="Download public Zenodo benchmark artifacts.")
    parser.add_argument("--update-registry", action="store_true", help="Update the CAMI2 row in the MAG candidate registry.")
    parser.add_argument("--force", action="store_true", help="Redownload existing artifact files and overwrite generated manifests.")
    parser.add_argument("--max-workspace-gb", type=float, default=500.0, help="Hard workspace cap in GB.")
    parser.add_argument(
        "--max-projected-workspace-gb",
        type=float,
        default=450.0,
        help="Refuse downloads if projected workspace usage exceeds this GB value.",
    )
    parser.add_argument("--json", action="store_true", help="Print preparation summary JSON to stdout.")
    return parser.parse_args()


def request_url(url: str, timeout: int = 90) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def request_json(url: str) -> dict[str, object]:
    return json.loads(request_url(url).decode())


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


def safe_filename(value: str) -> str:
    return "".join(char if char.isalnum() or char in {"-", "_", "."} else "_" for char in value)


def fetch_github_manifests() -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    target = INPUT_DIR / "manifests" / "github"
    target.mkdir(parents=True, exist_ok=True)
    for name in GITHUB_MANIFESTS:
        url = f"{GITHUB_RAW_BASE}/{name}"
        text = request_url(url).decode()
        path = target / name
        path.write_text(text)
        records.append(
            {
                "kind": "github_manifest",
                "name": name,
                "url": url,
                "path": str(path),
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
        )
    return records


def fetch_zenodo_records() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    record_summaries: list[dict[str, object]] = []
    files: list[dict[str, object]] = []
    for spec in ZENODO_RECORDS:
        record_id = spec["record_id"]
        data = request_json(f"{ZENODO_API}/{record_id}")
        metadata = data.get("metadata", {})
        license_data = metadata.get("license") if isinstance(metadata, dict) else {}
        license_id = ""
        if isinstance(license_data, dict):
            license_id = str(license_data.get("id", ""))
        title = str(metadata.get("title", "")) if isinstance(metadata, dict) else ""
        doi = str(data.get("doi", ""))
        conceptdoi = str(data.get("conceptdoi", ""))
        total_size = 0
        for file_info in data.get("files", []):
            if not isinstance(file_info, dict):
                continue
            links = file_info.get("links", {})
            download_url = ""
            if isinstance(links, dict):
                download_url = str(links.get("self") or links.get("download") or "")
            size = int(file_info.get("size") or 0)
            total_size += size
            key = str(file_info.get("key", ""))
            files.append(
                {
                    "kind": spec["kind"],
                    "record_id": record_id,
                    "record_title": title,
                    "doi": doi,
                    "conceptdoi": conceptdoi,
                    "license": license_id,
                    "purpose": spec["purpose"],
                    "filename": key,
                    "bytes": size,
                    "url": download_url,
                    "destination": str(INPUT_DIR / "benchmark_artifacts" / record_id / safe_filename(key)),
                    "downloaded": False,
                    "sha256": "",
                }
            )
        record_summaries.append(
            {
                "record_id": record_id,
                "kind": spec["kind"],
                "title": title,
                "doi": doi,
                "conceptdoi": conceptdoi,
                "license": license_id,
                "purpose": spec["purpose"],
                "file_count": len(data.get("files", [])),
                "bytes": total_size,
                "url": f"https://zenodo.org/record/{record_id}",
            }
        )
    return record_summaries, files


def download_file(entry: dict[str, object], force: bool) -> dict[str, object]:
    url = str(entry["url"])
    destination = Path(str(entry["destination"]))
    destination.parent.mkdir(parents=True, exist_ok=True)
    expected_size = int(entry["bytes"])
    if destination.exists() and not force:
        actual_size = destination.stat().st_size
        entry["downloaded"] = False
        entry["existing"] = True
        entry["sha256"] = sha256(destination)
        entry["local_bytes"] = actual_size
        entry["size_matches"] = actual_size == expected_size
        return entry

    tmp = destination.with_suffix(destination.suffix + ".part")
    if force and tmp.exists():
        tmp.unlink()
    existing = tmp.stat().st_size if tmp.exists() else 0
    if existing > expected_size:
        raise RuntimeError(f"Partial artifact is larger than expected: {tmp} ({existing} > {expected_size})")
    if existing == expected_size:
        tmp.replace(destination)
        existing = 0

    headers = {"User-Agent": USER_AGENT}
    if existing:
        headers["Range"] = f"bytes={existing}-"
    request = urllib.request.Request(url, headers=headers)
    print(f"Downloading artifact {destination.name}", flush=True)
    if existing:
        print(f"  Resuming from {round(existing / (1024**2), 1)} MiB", flush=True)
    with urllib.request.urlopen(request, timeout=180) as response:
        status = getattr(response, "status", response.getcode())
        mode = "ab" if existing and status == 206 else "wb"
        copied = existing if mode == "ab" else 0
        if existing and status != 206:
            print("  Server did not honor Range request; restarting this artifact", flush=True)
        next_notice = ((copied // (256 * 1024**2)) + 1) * (256 * 1024**2)
        with tmp.open(mode) as handle:
            while True:
                chunk = response.read(4 * 1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
                copied += len(chunk)
                if copied >= next_notice:
                    print(f"  {destination.name}: {round(copied / (1024**2), 1)} MiB downloaded", flush=True)
                    next_notice += 256 * 1024**2
    tmp.replace(destination)
    actual_size = destination.stat().st_size
    entry["downloaded"] = True
    entry["existing"] = False
    entry["sha256"] = sha256(destination)
    entry["local_bytes"] = actual_size
    entry["size_matches"] = actual_size == expected_size
    return entry

def write_tsv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def update_registry(summary: dict[str, object], artifact_gb: float) -> None:
    if not REGISTRY.exists():
        raise SystemExit(f"Registry not found: {REGISTRY}")
    with REGISTRY.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fields = reader.fieldnames or []
        rows = [dict(row) for row in reader]
    for row in rows:
        if row.get("candidate_id") != PROJECT_ID:
            continue
        row["status"] = "NEEDS_RAW_READ_URLS"
        row["source_url"] = GITHUB_TREE
        row["doi"] = "10.5281/zenodo.3632511;10.5281/zenodo.3663885;10.5281/zenodo.3664090"
        row["estimated_download_gb"] = f"{artifact_gb:.3f}"
        row["run_count"] = "64 samples in CAMI metadata; selected raw-read subset not yet available"
        row["truth_set_or_claim"] = "CAMI2 mouse-gut gold-standard pooled-assembly binning plus public reference assemblies/binnings"
        row["expected_outputs"] = "For downloaded artifacts: gold-standard binning, coverage table, reference MEGAHIT/metaSPAdes assemblies, MaxBin2/MetaBAT2 binnings. For nf-core/mag: blocked until raw FASTQ URLs are resolved."
        row["selection_decision"] = "Keep as primary MAG truth-set candidate, but block nf-core/mag execution until exact raw-read FASTQ URLs are available."
        row["next_action"] = "Find CAMI2 toy mouse-gut raw-read FASTQ URLs from the CAMI data portal or alternate archive; then write samplesheet and run nf-core/mag."
        row["author_code_status"] = "DOC_ONLY"
        row["author_code_url"] = "https://github.com/CAMI-challenge/data"
        row["license_or_reuse"] = "Downloaded Zenodo benchmark artifacts report CC-BY-4.0; raw-read portal terms still need confirmation."
        row["expected_disk_gb"] = "unknown"
        row["notes"] = (
            "CAMI Zenodo benchmark artifacts were resolved by metadata probe. Public artifact size is "
            f"{artifact_gb:.3f} GB. Raw FASTQ URLs were not exposed by the checked GitHub/Zenodo manifests."
        )
    with REGISTRY.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_reports(
    args: argparse.Namespace,
    summary: dict[str, object],
    github_records: list[dict[str, object]],
    zenodo_records: list[dict[str, object]],
    files: list[dict[str, object]],
) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    SHEET_DIR.mkdir(parents=True, exist_ok=True)

    fields = [
        "kind",
        "record_id",
        "record_title",
        "doi",
        "license",
        "filename",
        "bytes",
        "url",
        "destination",
        "downloaded",
        "existing",
        "local_bytes",
        "size_matches",
        "sha256",
    ]
    write_tsv(INPUT_DIR / "cami2_toy_mouse_gut_artifact_manifest.tsv", files, fields)
    write_tsv(
        INPUT_DIR / "cami2_toy_mouse_gut_zenodo_records.tsv",
        zenodo_records,
        ["record_id", "kind", "title", "doi", "conceptdoi", "license", "purpose", "file_count", "bytes", "url"],
    )
    write_tsv(INPUT_DIR / "cami2_toy_mouse_gut_github_manifests.tsv", github_records, ["kind", "name", "url", "path", "bytes", "sha256"])
    (INPUT_DIR / "cami2_toy_mouse_gut_preparation_summary.json").write_text(
        json.dumps(
            {
                "summary": summary,
                "github_manifests": github_records,
                "zenodo_records": zenodo_records,
                "files": files,
            },
            indent=2,
        )
        + "\n"
    )

    block_path = RUN_DIR / "run_001_blocked_reason.md"
    block_path.write_text(
        "# CAMI2 Toy Mouse Gut nf-core/mag Run Gate\n\n"
        "Status: `BLOCKED_FOR_RAW_READ_URLS`\n\n"
        "The public CAMI GitHub/Zenodo records inspected by the preparation helper expose benchmark manifests, "
        "gold-standard binning, reference assemblies, and reference binnings. They do not expose exact raw-read "
        "FASTQ URLs suitable for an `nf-core/mag` samplesheet.\n\n"
        "Do not run `nf-core/mag` for this candidate until exact raw FASTQ locations are identified and recorded.\n\n"
        "Planned command shape after raw reads are resolved:\n\n"
        "```bash\n"
        "bash 09_scripts/run_mag.sh \\\n"
        "  --samplesheet 02_samplesheets/_mag_biological_validation/cami2_toy_mouse_gut/mag_samplesheet.csv \\\n"
        "  --outdir 07_results/_mag_biological_validation/cami2_toy_mouse_gut/mag/run_001 \\\n"
        "  --pipeline-version 5.4.2 \\\n"
        "  -- --skip_maxbin2 true\n"
        "```\n"
    )

    report_path = REPORT_DIR / "cami2_toy_mouse_gut_preparation_plan.md"
    report_path.write_text(
        "# CAMI2 Toy Mouse Gut Preparation Plan\n\n"
        f"Generated: `{summary['timestamp_utc']}`\n\n"
        f"Mode: `{summary['mode']}`\n\n"
        f"Workspace before: `{summary['workspace_gb_before']} GB`\n\n"
        f"Artifact download total: `{summary['artifact_gb']} GB`\n\n"
        f"Projected workspace after artifact download: `{summary['projected_workspace_gb']} GB`\n\n"
        f"Projected workspace stop gate: `{summary['max_projected_workspace_gb']} GB`\n\n"
        f"Raw-read status: `{summary['raw_read_status']}`\n\n"
        "## Decision\n\n"
        f"{summary['decision']}\n\n"
        "## Public Artifacts Resolved\n\n"
        "| Kind | Record | Files | Size GB | License | Purpose |\n"
        "| --- | --- | ---: | ---: | --- | --- |\n"
        + "".join(
            f"| {row['kind']} | `{row['record_id']}` | {row['file_count']} | {round(int(row['bytes']) / (1024**3), 3)} | {row['license']} | {row['purpose']} |\n"
            for row in zenodo_records
        )
        + "\n## nf-core/mag Gate\n\n"
        "This preparation does not create an nf-core/mag samplesheet because exact raw FASTQ URLs were not found in the inspected sources. "
        "The candidate remains useful for truth/reference comparison once a raw-read route is identified.\n\n"
        "## Files Written\n\n"
        f"- `{INPUT_DIR / 'cami2_toy_mouse_gut_artifact_manifest.tsv'}`\n"
        f"- `{INPUT_DIR / 'cami2_toy_mouse_gut_zenodo_records.tsv'}`\n"
        f"- `{INPUT_DIR / 'cami2_toy_mouse_gut_github_manifests.tsv'}`\n"
        f"- `{INPUT_DIR / 'cami2_toy_mouse_gut_preparation_summary.json'}`\n"
        f"- `{block_path}`\n"
    )


def main() -> int:
    args = parse_args()
    download = bool(args.download_artifacts)
    workspace_before = workspace_usage_gb(ROOT)
    if workspace_before >= args.max_workspace_gb:
        raise SystemExit(f"ERROR: workspace is already {workspace_before} GB, at or above {args.max_workspace_gb} GB")

    github_records = fetch_github_manifests()
    zenodo_records, files = fetch_zenodo_records()
    artifact_bytes = sum(int(entry["bytes"]) for entry in files)
    artifact_gb = round(artifact_bytes / (1024**3), 3)
    projected = round(workspace_before + artifact_gb, 3)
    free_gb = round(shutil.disk_usage(ROOT).free / (1024**3), 3)
    if download and projected > args.max_projected_workspace_gb:
        raise SystemExit(
            f"ERROR: projected workspace usage {projected} GB exceeds stop gate {args.max_projected_workspace_gb} GB"
        )
    if download and free_gb < artifact_gb + 50:
        raise SystemExit(f"ERROR: free disk {free_gb} GB is too low for {artifact_gb} GB artifact download plus 50 GB reserve")

    if download:
        downloaded_files: list[dict[str, object]] = []
        for entry in files:
            downloaded_files.append(download_file(entry, args.force))
        files = downloaded_files

    raw_read_status = "BLOCKED_FOR_RAW_READ_URLS"
    decision = (
        "Public CAMI benchmark artifacts are available and safe to stage under the current disk gate. "
        "nf-core/mag execution remains blocked until exact raw-read FASTQ URLs are identified."
    )
    if not download:
        decision = (
            "Plan generated without downloading artifacts. Artifact download is safe under the projected disk gate, "
            "but nf-core/mag execution remains blocked until exact raw-read FASTQ URLs are identified."
        )

    summary = {
        "status": "PASS_WITH_LIMITATIONS",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project_id": PROJECT_ID,
        "mode": "download_artifacts" if download else "plan",
        "workspace_gb_before": workspace_before,
        "workspace_cap_gb": args.max_workspace_gb,
        "max_projected_workspace_gb": args.max_projected_workspace_gb,
        "free_disk_gb": free_gb,
        "artifact_bytes": artifact_bytes,
        "artifact_gb": artifact_gb,
        "projected_workspace_gb": projected,
        "zenodo_record_count": len(zenodo_records),
        "artifact_file_count": len(files),
        "github_manifest_count": len(github_records),
        "raw_read_status": raw_read_status,
        "nf_core_mag_runnable": False,
        "decision": decision,
        "input_dir": str(INPUT_DIR),
        "report_dir": str(REPORT_DIR),
    }

    write_reports(args, summary, github_records, zenodo_records, files)
    if args.update_registry:
        update_registry(summary, artifact_gb)

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"Status: {summary['status']}")
        print(f"Mode: {summary['mode']}")
        print(f"Artifact size: {summary['artifact_gb']} GB")
        print(f"Projected workspace: {summary['projected_workspace_gb']} GB")
        print(f"Raw-read status: {summary['raw_read_status']}")
        print(f"Report: {REPORT_DIR / 'cami2_toy_mouse_gut_preparation_plan.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Prepare public paper-reproduction inputs from the screened manifest."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "01_metadata" / "_paper_reproduction" / "paper_reproduction_manifest.tsv"
SAMPLESHEET_DIR = ROOT / "02_samplesheets" / "_paper_reproduction"
METADATA_DIR = ROOT / "01_metadata" / "_paper_reproduction"
MAX_WORKSPACE_GB = 500
DEFAULT_TAXPROFILER_DATABASE_SHEET_CANDIDATES = [
    "03_databases/taxprofiler/pluspf_16_2026-02-26_storage_databases.csv",
    "03_databases/taxprofiler/pluspf_16_2026-02-26_databases.csv",
]


PRIMER_DEFAULTS = {
    "gohl_mock20": ("CCGTGCCAGCMGCCGCGGTAA", "GGACTACHVGGGTWTCTAAT"),
}

RUN_DEFAULTS = {
    "dada2_mock12": {
        "outdir": "07_results/_paper_reproduction/dada2_mock12/ampliseq_asv_taxonomy_trunc240_160/",
        "ampliseq_mode": "--skip-cutadapt",
        "extra_args": "-- --trunclenf 240 --trunclenr 160 --decontam none --skip_qiime_downstream --skip_alpha_rarefaction --skip_diversity_indices",
        "reason": "mockrobiota mock-12 reads are already primer-trimmed; explicit truncation avoids over-aggressive automatic filtering; no control column is emitted because this one-sample mock has no meaningful negative-control or concentration design; QIIME2 downstream diversity is skipped because one-sample ordination is not part of the paper claim.",
    },
    "gohl_mock20": {
        "outdir": "07_results/_paper_reproduction/gohl_mock20/ampliseq_asv_taxonomy_trunc240_160/",
        "ampliseq_mode": "--skip-cutadapt",
        "extra_args": "-- --trunclenf 240 --trunclenr 160 --decontam none --skip_qiime_downstream --skip_alpha_rarefaction --skip_diversity_indices",
        "reason": "mockrobiota mock-20 reads are 301 bp and staged reads did not contain the listed forward primer in the first-read check; this one-sample mock is evaluated for ASV recovery and taxonomy, so decontam and one-sample QIIME2 diversity are skipped.",
    },
}


def default_taxprofiler_database_sheet() -> str:
    for candidate in DEFAULT_TAXPROFILER_DATABASE_SHEET_CANDIDATES:
        if (ROOT / candidate).exists():
            return candidate
    return DEFAULT_TAXPROFILER_DATABASE_SHEET_CANDIDATES[0]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download and stage one bounded public paper-reproduction dataset."
    )
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST, type=Path, help="Paper reproduction manifest TSV.")
    parser.add_argument("--id", required=True, help="reproduction_id to prepare.")
    parser.add_argument("--download", action="store_true", help="Download raw read URLs. Without this, only write planned files and commands.")
    parser.add_argument("--force", action="store_true", help="Overwrite generated samplesheets, provenance, and command files.")
    parser.add_argument("--redownload", action="store_true", help="Re-download existing FASTQ files instead of reusing them.")
    parser.add_argument("--max-workspace-gb", default=MAX_WORKSPACE_GB, type=int, help="Workspace soft cap in GB.")
    return parser.parse_args()


def workspace_usage_gb(path: Path) -> int:
    total = 0
    for file_path in path.rglob("*"):
        if ".git" in file_path.parts or ".nextflow" in file_path.parts:
            continue
        if file_path.is_file() or file_path.is_symlink():
            try:
                total += file_path.lstat().st_size
            except OSError:
                pass
    return int(total / (1024**3))


def read_manifest(path: Path, reproduction_id: str) -> dict[str, str]:
    if not path.exists():
        raise SystemExit(f"Manifest not found: {path}")
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for row in reader:
            if row.get("reproduction_id") == reproduction_id:
                return dict(row)
    raise SystemExit(f"No manifest row found for reproduction_id: {reproduction_id}")


def ensure_under_workspace(path: Path) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(ROOT)
    except ValueError as exc:
        raise SystemExit(f"Path escapes workspace: {path}") from exc
    return resolved


def filename_from_url(url: str) -> str:
    name = Path(urlparse(url).path).name
    if not name:
        raise SystemExit(f"Cannot determine filename from URL: {url}")
    return name


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_file(url: str, dest: Path, force: bool) -> tuple[str, int]:
    if dest.exists() and not force:
        return sha256(dest), dest.stat().st_size
    tmp = dest.with_suffix(dest.suffix + ".part")
    if tmp.exists():
        tmp.unlink()
    with urllib.request.urlopen(url, timeout=120) as response, tmp.open("wb") as handle:
        shutil.copyfileobj(response, handle)
    tmp.replace(dest)
    return sha256(dest), dest.stat().st_size


def write_tsv(path: Path, rows: list[dict[str, str]], fieldnames: list[str], force: bool) -> None:
    if path.exists() and not force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str], force: bool) -> None:
    if path.exists() and not force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_outputs(row: dict[str, str], local_fastqs: list[Path], force: bool) -> dict[str, str]:
    rid = row["reproduction_id"]
    route = row["route"]
    sample_name = rid
    outputs: dict[str, str] = {}
    defaults = RUN_DEFAULTS.get(rid, {})
    result_dir = defaults.get("outdir", row["result_dir"])

    if route == "ampliseq":
        samplesheet = SAMPLESHEET_DIR / f"{rid}_ampliseq_samplesheet.tsv"
        metadata = METADATA_DIR / f"{rid}_ampliseq_metadata.tsv"
        if len(local_fastqs) != 2:
            raise SystemExit(f"ampliseq preparation expects paired FASTQ URLs for {rid}")
        write_tsv(
            samplesheet,
            [
                {
                    "sample": sample_name,
                    "fastq_1": str(local_fastqs[0].resolve()),
                    "fastq_2": str(local_fastqs[1].resolve()),
                    "run": "run1",
                }
            ],
            ["sample", "fastq_1", "fastq_2", "run"],
            force,
        )
        write_tsv(
            metadata,
            [
                {
                    "sampleID": sample_name,
                    "paper": row["first_author_year"],
                    "dataset_id": row["dataset_id"],
                    "study_type": row["study_type"],
                    "description": row["expected_result"],
                }
            ],
            ["sampleID", "paper", "dataset_id", "study_type", "description"],
            force,
        )
        mode = defaults.get("ampliseq_mode")
        command = (
            f"env NXF_VER=25.04.8 bash 09_scripts/run_ampliseq.sh "
            f"--samplesheet {samplesheet.relative_to(ROOT)} "
            f"--metadata {metadata.relative_to(ROOT)} "
            f"--outdir {result_dir} "
            f"--pipeline-version {row['pipeline_version']} "
        )
        if mode == "--skip-cutadapt":
            command += "--skip-cutadapt"
        else:
            fw, rv = PRIMER_DEFAULTS.get(rid, ("<FW_PRIMER>", "<RV_PRIMER>"))
            command += f"--fw-primer {fw} --rv-primer {rv}"
        extra_args = defaults.get("extra_args", "")
        if extra_args:
            command += f" {extra_args}"
        outputs.update(
            samplesheet=str(samplesheet),
            metadata=str(metadata),
            command=command,
            run_reason=defaults.get("reason", "standard manifest-driven ampliseq run"),
        )

    elif route == "taxprofiler":
        samplesheet = SAMPLESHEET_DIR / f"{rid}_taxprofiler_samplesheet.csv"
        if len(local_fastqs) != 2:
            raise SystemExit(f"taxprofiler preparation expects paired FASTQ URLs for {rid}")
        write_csv(
            samplesheet,
            [
                {
                    "sample": sample_name,
                    "run_accession": f"{rid}_run1",
                    "instrument_platform": "ILLUMINA",
                    "fastq_1": str(local_fastqs[0].resolve()),
                    "fastq_2": str(local_fastqs[1].resolve()),
                    "fasta": "",
                }
            ],
            ["sample", "run_accession", "instrument_platform", "fastq_1", "fastq_2", "fasta"],
            force,
        )
        command = (
            f"env NXF_VER=25.04.8 bash 09_scripts/run_taxprofiler.sh "
            f"--samplesheet {samplesheet.relative_to(ROOT)} "
            f"--databases {default_taxprofiler_database_sheet()} "
            f"--outdir {result_dir} "
            f"--pipeline-version {row['pipeline_version']} "
            f"-- --run_kraken2 --run_bracken"
        )
        outputs.update(samplesheet=str(samplesheet), command=command)
    else:
        raise SystemExit(f"Route preparation is not implemented yet: {route}")

    return outputs


def main() -> int:
    args = parse_args()
    row = read_manifest(args.manifest, args.id)
    usage = workspace_usage_gb(ROOT)
    if usage >= args.max_workspace_gb:
        raise SystemExit(f"Workspace is {usage} GB, at or above {args.max_workspace_gb} GB cap")

    input_dir = ensure_under_workspace(ROOT / row["planned_data_location"])
    if not str(input_dir.relative_to(ROOT)).startswith("07_results/_paper_reproduction/"):
        raise SystemExit("planned_data_location must be under 07_results/_paper_reproduction/")
    input_dir.mkdir(parents=True, exist_ok=True)

    urls = [url for url in row["raw_read_urls"].split("|") if url]
    local_fastqs = [input_dir / filename_from_url(url) for url in urls]
    downloads = []
    for url, dest in zip(urls, local_fastqs):
        record = {"url": url, "path": str(dest), "downloaded": False, "sha256": "", "bytes": 0}
        if args.download:
            digest, size = download_file(url, dest, args.redownload)
            record.update(downloaded=True, sha256=digest, bytes=size)
        downloads.append(record)

    outputs = build_outputs(row, local_fastqs, args.force)
    provenance = {
        "reproduction_id": args.id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "paper_title": row["paper_title"],
        "doi": row["doi"],
        "dataset_repository": row["dataset_repository"],
        "dataset_id": row["dataset_id"],
        "route": row["route"],
        "nfcore_pipeline": row["nfcore_pipeline"],
        "pipeline_version": row["pipeline_version"],
        "expected_result": row["expected_result"],
        "comparison_metric": row["comparison_metric"],
        "downloads": downloads,
        "outputs": outputs,
    }
    provenance_path = input_dir.parent / "input_provenance.json"
    with provenance_path.open("w") as handle:
        json.dump(provenance, handle, indent=2)
        handle.write("\n")

    checksum_path = input_dir.parent / "input_sha256.tsv"
    with checksum_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=["sha256", "bytes", "path", "url"])
        writer.writeheader()
        for record in downloads:
            writer.writerow(
                {
                    "sha256": record["sha256"],
                    "bytes": record["bytes"],
                    "path": record["path"],
                    "url": record["url"],
                }
            )

    command_path = input_dir.parent / "next_command.sh"
    command_path.write_text("#!/usr/bin/env bash\nset -euo pipefail\n" + outputs["command"] + "\n")
    command_path.chmod(0o755)

    print(f"Prepared: {args.id}")
    print(f"Downloaded: {'yes' if args.download else 'no'}")
    print(f"Input directory: {input_dir}")
    print(f"Provenance: {provenance_path}")
    print(f"Next command: {command_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

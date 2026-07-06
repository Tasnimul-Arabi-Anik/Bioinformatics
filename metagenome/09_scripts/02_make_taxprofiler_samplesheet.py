#!/usr/bin/env python3
"""Create an nf-core/taxprofiler samplesheet from master metadata."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse


ROOT_DIR = Path(__file__).resolve().parents[1]
REQUIRED_COLUMNS = {
    "sample",
    "project",
    "input_type",
    "platform",
    "read1",
    "read2",
}
FASTQ_SUFFIXES = (".fastq.gz", ".fq.gz")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate an nf-core/taxprofiler samplesheet for shotgun paired-end rows."
    )
    parser.add_argument("--metadata", required=True, help="Input master metadata CSV.")
    parser.add_argument("--output", help="Output samplesheet path.")
    parser.add_argument("--project", help="Optional project filter.")
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Write rows even if referenced local files are missing.",
    )
    parser.add_argument(
        "--allow-bad-extension",
        action="store_true",
        help="Allow FASTQ paths that do not end in .fastq.gz or .fq.gz.",
    )
    parser.add_argument("--force", action="store_true", help="Overwrite an existing output file.")
    return parser.parse_args()


def is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https", "ftp", "s3", "gs"}


def resolve_path(value: str) -> Path:
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    return (ROOT_DIR / path).resolve()


def clean(value: object) -> str:
    return str(value or "").strip()


def validate_columns(fieldnames: list[str] | None) -> None:
    if not fieldnames:
        raise SystemExit("ERROR: Metadata file has no header row.")
    missing = sorted(REQUIRED_COLUMNS.difference(fieldnames))
    if missing:
        raise SystemExit(f"ERROR: Metadata is missing required columns: {', '.join(missing)}")


def default_output(project: str | None) -> Path:
    if project:
        return ROOT_DIR / "02_samplesheets" / project / "taxprofiler_samplesheet.csv"
    return ROOT_DIR / "02_samplesheets" / "taxprofiler_samplesheet.csv"


def make_run_accessions(samples: list[str]) -> dict[int, str]:
    counts: dict[str, int] = defaultdict(int)
    totals: dict[str, int] = defaultdict(int)
    for sample in samples:
        totals[sample] += 1
    result: dict[int, str] = {}
    for idx, sample in enumerate(samples):
        counts[sample] += 1
        if totals[sample] == 1:
            result[idx] = sample
        else:
            result[idx] = f"{sample}_run{counts[sample]}"
    return result


def main() -> int:
    args = parse_args()
    metadata_path = resolve_path(args.metadata)
    if not metadata_path.exists():
        print(f"ERROR: Metadata file does not exist: {metadata_path}", file=sys.stderr)
        return 1

    output_path = resolve_path(args.output) if args.output else default_output(args.project)
    if output_path.exists() and not args.force:
        print(f"ERROR: Output exists; use --force to overwrite: {output_path}", file=sys.stderr)
        return 1

    warnings: list[str] = []
    selected: list[dict[str, str]] = []

    with metadata_path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        validate_columns(reader.fieldnames)
        for line_number, row in enumerate(reader, start=2):
            project = clean(row.get("project"))
            if args.project and project != args.project:
                continue
            if clean(row.get("input_type")).lower() != "shotgun":
                continue

            sample = clean(row.get("sample"))
            read1 = clean(row.get("read1"))
            read2 = clean(row.get("read2"))
            platform = clean(row.get("platform")) or "ILLUMINA"

            if not sample:
                warnings.append(f"line {line_number}: missing sample; skipped")
                continue
            if not read1 or not read2:
                warnings.append(f"{sample}: shotgun taxprofiler row needs read1 and read2; skipped")
                continue

            for label, value in (("read1", read1), ("read2", read2)):
                if not is_url(value):
                    path = resolve_path(value)
                    if not path.exists():
                        warnings.append(f"{sample}: missing {label}: {path}")
                    if not args.allow_bad_extension and not str(path).endswith(FASTQ_SUFFIXES):
                        warnings.append(f"{sample}: {label} should be gzipped FASTQ: {path}")

            selected.append(
                {
                    "sample": sample,
                    "instrument_platform": platform,
                    "fastq_1": read1 if is_url(read1) else str(resolve_path(read1)),
                    "fastq_2": read2 if is_url(read2) else str(resolve_path(read2)),
                    "fasta": "",
                }
            )

    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    blocking = [
        warning
        for warning in warnings
        if ("missing " in warning and not args.allow_missing)
        or ("should be gzipped FASTQ" in warning and not args.allow_bad_extension)
    ]
    if blocking:
        print("ERROR: Validation failed; fix paths or use explicit allow flags.", file=sys.stderr)
        return 1

    if not selected:
        print("ERROR: No eligible shotgun paired-end rows found.", file=sys.stderr)
        return 1

    run_accessions = make_run_accessions([row["sample"] for row in selected])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="") as handle:
        fieldnames = ["sample", "run_accession", "instrument_platform", "fastq_1", "fastq_2", "fasta"]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for idx, row in enumerate(selected):
            writer.writerow({"run_accession": run_accessions[idx], **row})

    print(f"Wrote {len(selected)} taxprofiler rows to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


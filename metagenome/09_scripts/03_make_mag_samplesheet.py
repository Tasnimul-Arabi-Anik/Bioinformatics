#!/usr/bin/env python3
"""Create an nf-core/mag samplesheet from master metadata."""

from __future__ import annotations

import argparse
import csv
import sys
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
    "long_reads",
    "group",
}
FASTQ_SUFFIXES = (".fastq.gz", ".fq.gz")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate an nf-core/mag samplesheet.")
    parser.add_argument("--metadata", required=True, help="Input master metadata CSV.")
    parser.add_argument("--output", help="Output samplesheet path.")
    parser.add_argument("--project", help="Optional project filter.")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing output file.")
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Write rows even if referenced local files are missing.",
    )
    parser.add_argument(
        "--allow-single-end",
        action="store_true",
        help="Allow shotgun rows with read1 but no read2. nf-core/mag then needs --single_end.",
    )
    parser.add_argument(
        "--allow-bad-extension",
        action="store_true",
        help="Allow FASTQ paths that do not end in .fastq.gz or .fq.gz.",
    )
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


def normalize_short_read_platform(value: str) -> str:
    platform = clean(value) or "ILLUMINA"
    if "=" not in platform:
        return platform
    parts: dict[str, str] = {}
    for item in platform.split(";"):
        if "=" not in item:
            continue
        key, raw = item.split("=", 1)
        parts[key.strip()] = raw.strip()
    return parts.get("samplesheet_platform") or parts.get("true_platform") or platform


def validate_columns(fieldnames: list[str] | None) -> None:
    if not fieldnames:
        raise SystemExit("ERROR: Metadata file has no header row.")
    missing = sorted(REQUIRED_COLUMNS.difference(fieldnames))
    if missing:
        raise SystemExit(f"ERROR: Metadata is missing required columns: {', '.join(missing)}")


def default_output(project: str | None) -> Path:
    if project:
        return ROOT_DIR / "02_samplesheets" / project / "mag_samplesheet.csv"
    return ROOT_DIR / "02_samplesheets" / "mag_samplesheet.csv"


def normalized_path(value: str) -> str:
    if not value:
        return ""
    return value if is_url(value) else str(resolve_path(value))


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

    rows: list[dict[str, str]] = []
    warnings: list[str] = []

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
            long_reads = clean(row.get("long_reads"))
            group = clean(row.get("group")) or "0"
            platform = normalize_short_read_platform(clean(row.get("platform")))
            long_platform = "OXFORD_NANOPORE" if long_reads else ""

            if not sample:
                warnings.append(f"line {line_number}: missing sample; skipped")
                continue
            if read1 and not read2 and not args.allow_single_end:
                warnings.append(f"{sample}: read1 without read2 skipped; use --allow-single-end if intended")
                continue
            if not read1 and not long_reads:
                warnings.append(f"{sample}: no short or long reads; skipped")
                continue

            for label, value in (("read1", read1), ("read2", read2), ("long_reads", long_reads)):
                if not value or is_url(value):
                    continue
                path = resolve_path(value)
                if not path.exists():
                    warnings.append(f"{sample}: missing {label}: {path}")
                if not args.allow_bad_extension and not str(path).endswith(FASTQ_SUFFIXES):
                    warnings.append(f"{sample}: {label} should be gzipped FASTQ: {path}")

            rows.append(
                {
                    "sample": sample,
                    "group": group,
                    "short_reads_1": normalized_path(read1),
                    "short_reads_2": normalized_path(read2),
                    "long_reads": normalized_path(long_reads),
                    "short_reads_platform": platform if read1 else "",
                    "long_reads_platform": long_platform,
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

    if not rows:
        print("ERROR: No eligible shotgun rows found.", file=sys.stderr)
        return 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "sample",
        "group",
        "short_reads_1",
        "short_reads_2",
        "long_reads",
        "short_reads_platform",
        "long_reads_platform",
    ]
    with output_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} mag rows to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

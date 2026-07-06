#!/usr/bin/env python3
"""Create an nf-core/funcscan samplesheet from assemblies or MAG/bin FASTA paths."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from urllib.parse import urlparse


ROOT_DIR = Path(__file__).resolve().parents[1]
REQUIRED_COLUMNS = {"sample", "project", "assembly", "bins"}
FASTA_SUFFIXES = (".fasta", ".fa", ".fna", ".fasta.gz", ".fa.gz", ".fna.gz")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate an nf-core/funcscan samplesheet.")
    parser.add_argument("--metadata", required=True, help="Input master metadata CSV.")
    parser.add_argument("--output", help="Output samplesheet path.")
    parser.add_argument("--project", help="Optional project filter.")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing output file.")
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Write rows even if referenced local files are missing.",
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


def validate_columns(fieldnames: list[str] | None) -> None:
    if not fieldnames:
        raise SystemExit("ERROR: Metadata file has no header row.")
    missing = sorted(REQUIRED_COLUMNS.difference(fieldnames))
    if missing:
        raise SystemExit(f"ERROR: Metadata is missing required columns: {', '.join(missing)}")


def default_output(project: str | None) -> Path:
    if project:
        return ROOT_DIR / "02_samplesheets" / project / "funcscan_samplesheet.csv"
    return ROOT_DIR / "02_samplesheets" / "funcscan_samplesheet.csv"


def is_fasta(path: Path | str) -> bool:
    value = str(path).lower()
    return value.endswith(FASTA_SUFFIXES)


def split_paths(value: str) -> list[str]:
    return [item.strip() for item in value.split(";") if item.strip()]


def collect_fasta_entries(sample: str, value: str, source: str, warnings: list[str]) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for item in split_paths(value):
        if is_url(item):
            if not is_fasta(item):
                warnings.append(f"{sample}: {source} URL does not look like FASTA: {item}")
            entries.append((f"{sample}_{source}", item))
            continue

        path = resolve_path(item)
        if path.is_dir():
            fasta_files = sorted(p for p in path.iterdir() if p.is_file() and is_fasta(p))
            if not fasta_files:
                warnings.append(f"{sample}: no FASTA files found in {source} directory: {path}")
            for fasta in fasta_files:
                entries.append((f"{sample}_{fasta.stem.replace('.', '_')}", str(fasta)))
        else:
            if not path.exists():
                warnings.append(f"{sample}: missing {source}: {path}")
            if not is_fasta(path):
                warnings.append(f"{sample}: {source} does not look like FASTA: {path}")
            entries.append((f"{sample}_{source}", str(path)))
    return entries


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

            sample = clean(row.get("sample"))
            assembly = clean(row.get("assembly"))
            bins = clean(row.get("bins"))
            if not sample:
                warnings.append(f"line {line_number}: missing sample; skipped")
                continue
            if not assembly and not bins:
                continue

            entries = []
            if assembly:
                entries.extend(collect_fasta_entries(sample, assembly, "assembly", warnings))
            if bins:
                entries.extend(collect_fasta_entries(sample, bins, "bins", warnings))

            for entry_sample, fasta in entries:
                rows.append({"sample": entry_sample, "fasta": fasta})

    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    blocking = [
        warning
        for warning in warnings
        if ("missing " in warning or "no FASTA files" in warning) and not args.allow_missing
    ]
    if blocking:
        print("ERROR: Validation failed; fix FASTA paths or use --allow-missing.", file=sys.stderr)
        return 1

    if not rows:
        print("ERROR: No assembly or bins FASTA paths found.", file=sys.stderr)
        return 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["sample", "fasta"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} funcscan rows to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


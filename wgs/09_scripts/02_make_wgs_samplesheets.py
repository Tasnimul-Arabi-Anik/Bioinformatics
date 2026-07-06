#!/usr/bin/env python3
"""Generate WGS route samplesheets from a single master metadata CSV."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_COLUMNS = {
    "sample_id",
    "input_type",
    "fastq_1",
    "fastq_2",
    "single_fastq",
    "long_fastq",
    "assembly",
    "reference",
    "genome_size",
    "species",
    "analysis_scope",
    "notes",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, required=True, help="Master metadata CSV.")
    parser.add_argument("--project", required=True, help="Project name.")
    parser.add_argument("--outdir", type=Path, help="Output directory. Defaults to 02_samplesheets/<project>.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing generated samplesheets.")
    parser.add_argument("--allow-missing", action="store_true", help="Do not fail when input paths are missing.")
    parser.add_argument("--json", action="store_true", help="Print a machine-readable summary.")
    return parser.parse_args()


def fail(message: str) -> None:
    raise SystemExit(f"ERROR: {message}")


def clean(value: str | None) -> str:
    value = (value or "").strip()
    return "" if value in {"NA", "na", "None", "none", "."} else value


def absolute_path(value: str, metadata_dir: Path) -> str:
    if not value:
        return ""
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = metadata_dir / path
    return str(path.resolve(strict=False))


def validate_path(value: str, label: str, allow_missing: bool) -> None:
    if not value:
        return
    path = Path(value)
    if not path.exists() and not allow_missing:
        fail(f"{label} does not exist: {value}")


def read_metadata(path: Path, allow_missing: bool) -> list[dict[str, str]]:
    if not path.exists():
        fail(f"metadata does not exist: {path}")
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            fail("metadata has no header")
        missing = REQUIRED_COLUMNS.difference(reader.fieldnames)
        if missing:
            fail(f"metadata missing required columns: {', '.join(sorted(missing))}")
        rows: list[dict[str, str]] = []
        seen: set[str] = set()
        for row in reader:
            sample_id = clean(row.get("sample_id"))
            if not sample_id:
                continue
            if sample_id in seen:
                fail(f"duplicate sample_id: {sample_id}")
            seen.add(sample_id)
            normalized = {key: clean(row.get(key)) for key in REQUIRED_COLUMNS}
            for key in ("fastq_1", "fastq_2", "single_fastq", "long_fastq", "assembly", "reference"):
                normalized[key] = absolute_path(normalized[key], path.parent)
                validate_path(normalized[key], f"{sample_id}:{key}", allow_missing)
            rows.append(normalized)
    if not rows:
        fail("metadata has no usable sample rows")
    return rows


def require_writable(path: Path, force: bool) -> None:
    if path.exists() and not force:
        fail(f"refusing to overwrite existing file without --force: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]], force: bool) -> None:
    require_writable(path, force)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_tsv(path: Path, fieldnames: list[str], rows: list[dict[str, str]], force: bool) -> None:
    require_writable(path, force)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()
    outdir = args.outdir or ROOT / "02_samplesheets" / args.project
    rows = read_metadata(args.metadata, args.allow_missing)

    bactopia_inventory_rows: list[dict[str, str]] = []
    bacass_rows: list[dict[str, str]] = []
    bactmap_rows: list[dict[str, str]] = []
    assembly_rows: list[dict[str, str]] = []

    for row in rows:
        sample = row["sample_id"]
        has_reads = bool(row["fastq_1"] and row["fastq_2"])
        has_long = bool(row["long_fastq"])
        has_assembly = bool(row["assembly"])

        if has_reads or has_long or has_assembly:
            if has_assembly and not has_reads and not has_long:
                runtype = "assembly"
            elif has_reads and has_long:
                runtype = "hybrid"
            elif has_long:
                runtype = "ont"
            else:
                runtype = "paired-end"
            bactopia_inventory_rows.append(
                {
                    "sample": sample,
                    "runtype": runtype,
                    "genome_size": row["genome_size"],
                    "species": row["species"],
                    "r1": row["fastq_1"],
                    "r2": row["fastq_2"],
                    "ont": row["long_fastq"],
                    "assembly": row["assembly"],
                }
            )

        if has_reads or has_long:
            bacass_rows.append(
                {
                    "ID": sample,
                    "R1": row["fastq_1"] or "NA",
                    "R2": row["fastq_2"] or "NA",
                    "LongFastQ": row["long_fastq"] or "NA",
                    "Fast5": "NA",
                    "GenomeSize": row["genome_size"] or "NA",
                }
            )

        if has_reads and row["reference"]:
            bactmap_rows.append(
                {
                    "sample": sample,
                    "fastq_1": row["fastq_1"],
                    "fastq_2": row["fastq_2"],
                }
            )

        if has_assembly:
            assembly_rows.append(
                {
                    "sample_id": sample,
                    "assembly": row["assembly"],
                    "species": row["species"],
                    "genome_size": row["genome_size"],
                    "notes": row["notes"],
                }
            )

    outputs: dict[str, int] = {}
    if bactopia_inventory_rows:
        path = outdir / "bactopia_workspace_inputs.tsv"
        write_tsv(path, ["sample", "runtype", "genome_size", "species", "r1", "r2", "ont", "assembly"], bactopia_inventory_rows, args.force)
        outputs[str(path)] = len(bactopia_inventory_rows)
    if bacass_rows:
        path = outdir / "bacass_samplesheet.tsv"
        write_tsv(path, ["ID", "R1", "R2", "LongFastQ", "Fast5", "GenomeSize"], bacass_rows, args.force)
        outputs[str(path)] = len(bacass_rows)
    if bactmap_rows:
        path = outdir / "bactmap_samplesheet.csv"
        write_csv(path, ["sample", "fastq_1", "fastq_2"], bactmap_rows, args.force)
        outputs[str(path)] = len(bactmap_rows)
    if assembly_rows:
        path = outdir / "wgs_assemblies.tsv"
        write_tsv(path, ["sample_id", "assembly", "species", "genome_size", "notes"], assembly_rows, args.force)
        outputs[str(path)] = len(assembly_rows)

    if not outputs:
        fail("no route samplesheets were generated; check input_type and path columns")

    if args.json:
        import json

        print(json.dumps({"project": args.project, "outputs": outputs}, indent=2, sort_keys=True))
    else:
        for path, count in outputs.items():
            print(f"WROTE\t{count}\t{path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        sys.exit(1)

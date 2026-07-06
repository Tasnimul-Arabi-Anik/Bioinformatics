#!/usr/bin/env python3
"""Normalize FetchM/FetchM2 metadata into labels for pangenome figures."""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path


MISSING = {"", "absent", "missing", "na", "n/a", "none", "not reported", "unknown", "unavailable"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, required=True, help="FetchM/FetchM2 CSV/TSV metadata file.")
    parser.add_argument("--output", type=Path, required=True, help="Normalized TSV output.")
    return parser.parse_args()


def clean(value: object | None) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.lower() in MISSING else text


def accession_key(value: str) -> str:
    match = re.search(r"GC[AF]_(\d+\.\d+)", value or "")
    return match.group(1) if match else ""


def first(row: dict[str, str], names: list[str]) -> str:
    lower_map = {key.lower(): key for key in row}
    for name in names:
        key = lower_map.get(name.lower())
        if key is not None:
            value = clean(row.get(key))
            if value:
                return value
    return ""


def country_from_location(value: str) -> str:
    value = clean(value)
    if not value:
        return "Not reported"
    country = value.split(":", 1)[0].strip()
    return country if country.lower() not in MISSING else "Not reported"


def sniff_reader(path: Path) -> tuple[csv.DictReader, object]:
    handle = path.open(newline="")
    sample = handle.read(4096)
    handle.seek(0)
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t")
    except csv.Error:
        dialect = csv.excel_tab if "\t" in sample else csv.excel
    return csv.DictReader(handle, dialect=dialect), handle


def normalize_source(value: str) -> str:
    value = clean(value).replace("_", " ")
    if not value:
        return "NA"
    lower = value.lower()
    if lower in MISSING:
        return "NA"
    if lower in {"fish", "danio rerio"}:
        return "fish"
    if lower == "homo sapiens":
        return "Homo sapiens"
    if lower in {"seawater", "sea water"}:
        return "sea water"
    if "sugarcane" in lower:
        return "sugarcane-associated"
    if lower in {"proximal colonic tissues", "proximal colonic tissue"}:
        return "proximal colonic tissue"
    return value


def main() -> None:
    args = parse_args()
    if not args.metadata.is_file():
        raise SystemExit(f"Missing metadata file: {args.metadata}")

    rows: list[dict[str, str]] = []
    reader, handle = sniff_reader(args.metadata)
    with handle:
        for row in reader:
            accession = first(row, ["Assembly Accession", "assembly_accession", "accession", "Sequences", "tree_label"])
            tree_label = first(row, ["tree_label", "sample", "sample_id", "Assembly Name", "assembly_name"])
            key = accession_key(accession) or accession_key(tree_label)
            strain = first(
                row,
                [
                    "Organism Infraspecific Names Strain",
                    "strain_or_isolate",
                    "strain",
                    "isolate",
                    "Assembly Name",
                ],
            )
            country = first(row, ["country"])
            if not country:
                country = country_from_location(first(row, ["Geographic Location", "geo_loc_name", "location"]))
            source = first(row, ["Host", "host", "Isolation Source", "isolation_source", "source"])
            rows.append(
                {
                    "sample_id": tree_label or accession or key,
                    "accession": accession,
                    "accession_key": key,
                    "strain": strain or tree_label or accession or key,
                    "country": country or "Not reported",
                    "source": normalize_source(source),
                    "tree_label": tree_label,
                }
            )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["sample_id", "accession", "accession_key", "strain", "country", "source", "tree_label"]
    with args.output.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()

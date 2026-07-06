#!/usr/bin/env python3
"""Extract strict core SNP sites from an aligned multi-FASTA file.

This is a small fallback for workstations where snp-sites is not installed.
It keeps only columns where every genome has A/C/G/T and at least two alleles
are present. The output is suitable for IQ-TREE with ascertainment correction.
"""

from __future__ import annotations

import argparse
from pathlib import Path


VALID_BASES = set("ACGT")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Aligned FASTA input.")
    parser.add_argument("--output", type=Path, required=True, help="Strict SNP FASTA output.")
    parser.add_argument(
        "--report",
        type=Path,
        help="Optional TSV report path. Defaults to <output>.summary.tsv.",
    )
    return parser.parse_args()


def read_fasta(path: Path) -> list[tuple[str, str]]:
    if not path.is_file():
        raise SystemExit(f"Missing FASTA alignment: {path}")
    records: list[tuple[str, str]] = []
    name: str | None = None
    chunks: list[str] = []
    with path.open() as handle:
        for raw in handle:
            line = raw.strip()
            if not line:
                continue
            if line.startswith(">"):
                if name is not None:
                    records.append((name, "".join(chunks).upper()))
                name = line[1:].split()[0]
                chunks = []
            else:
                chunks.append(line)
    if name is not None:
        records.append((name, "".join(chunks).upper()))
    if len(records) < 2:
        raise SystemExit(f"Need at least two FASTA records, found {len(records)} in {path}")
    lengths = {len(seq) for _, seq in records}
    if len(lengths) != 1:
        raise SystemExit(f"Alignment has inconsistent sequence lengths: {sorted(lengths)}")
    return records


def wrap(seq: str, width: int = 80) -> str:
    return "\n".join(seq[i : i + width] for i in range(0, len(seq), width))


def main() -> None:
    args = parse_args()
    records = read_fasta(args.input)
    names = [name for name, _ in records]
    seqs = [seq for _, seq in records]
    aln_len = len(seqs[0])
    keep_indices: list[int] = []
    skipped_ambiguous = 0
    skipped_constant = 0

    for idx in range(aln_len):
        column = [seq[idx] for seq in seqs]
        alleles = set(column)
        if not alleles <= VALID_BASES:
            skipped_ambiguous += 1
            continue
        if len(alleles) < 2:
            skipped_constant += 1
            continue
        keep_indices.append(idx)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w") as handle:
        for name, seq in zip(names, seqs):
            snp_seq = "".join(seq[idx] for idx in keep_indices)
            handle.write(f">{name}\n{wrap(snp_seq)}\n")

    report = args.report or args.output.with_suffix(args.output.suffix + ".summary.tsv")
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open("w") as handle:
        handle.write("metric\tvalue\n")
        handle.write(f"taxa\t{len(records)}\n")
        handle.write(f"alignment_sites\t{aln_len}\n")
        handle.write(f"strict_snp_sites\t{len(keep_indices)}\n")
        handle.write(f"skipped_ambiguous_or_gap_sites\t{skipped_ambiguous}\n")
        handle.write(f"skipped_constant_sites\t{skipped_constant}\n")

    if not keep_indices:
        raise SystemExit("No strict SNP sites were found; output was written but IQ-TREE SNP run should be skipped.")


if __name__ == "__main__":
    main()


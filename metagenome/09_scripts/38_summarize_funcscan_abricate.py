#!/usr/bin/env python3
"""Summarize nf-core/funcscan ABRicate outputs for bounded AMR reports."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create reusable JSON/TSV/Markdown summaries from nf-core/funcscan ABRicate outputs."
    )
    parser.add_argument("--result-dir", required=True, type=Path, help="nf-core/funcscan result directory.")
    parser.add_argument("--outdir", required=True, type=Path, help="Output report directory.")
    parser.add_argument("--project", required=True, help="Project or publication identifier.")
    parser.add_argument("--database-label", required=True, help="ABRicate database label, e.g. card or resfinder.")
    parser.add_argument("--pipeline-version", required=True, help="nf-core/funcscan version or run label.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing summary outputs.")
    return parser.parse_args()


def require_dir(path: Path, label: str) -> None:
    if not path.exists() or not path.is_dir():
        raise SystemExit(f"ERROR: Missing {label}: {path}")


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if not reader.fieldnames:
            raise SystemExit(f"ERROR: TSV has no header: {path}")
        return [dict(row) for row in reader]


def write_tsv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def split_classes(value: str) -> list[str]:
    normalized = (value or "").replace(",", ";")
    return [part.strip() for part in normalized.split(";") if part.strip()]


def safe_float(value: str) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def find_raw_files(result_dir: Path) -> list[Path]:
    return sorted((result_dir / "arg" / "abricate").glob("*/*.txt"))


def find_hamronized_files(result_dir: Path) -> list[Path]:
    return sorted((result_dir / "arg" / "hamronization" / "abricate").glob("*.tsv"))


def main() -> int:
    args = parse_args()
    require_dir(args.result_dir, "result directory")
    if args.outdir.exists() and any(args.outdir.iterdir()) and not args.force:
        raise SystemExit(f"ERROR: Output directory is not empty; use --force: {args.outdir}")
    args.outdir.mkdir(parents=True, exist_ok=True)

    raw_files = find_raw_files(args.result_dir)
    hamronized_files = find_hamronized_files(args.result_dir)
    combined = args.result_dir / "reports" / "hamronization_summarize" / "hamronization_combined_report.tsv"
    if not raw_files:
        raise SystemExit(f"ERROR: No ABRicate raw output files found under {args.result_dir}")
    if not hamronized_files:
        raise SystemExit(f"ERROR: No HAMRONized ABRicate TSV files found under {args.result_dir}")

    raw_rows_by_sample: dict[str, list[dict[str, str]]] = {}
    for path in raw_files:
        rows = read_tsv(path)
        sample = path.parent.name
        raw_rows_by_sample[sample] = rows

    ham_rows = read_tsv(combined) if combined.exists() and combined.stat().st_size else []
    if not ham_rows:
        for path in hamronized_files:
            ham_rows.extend(read_tsv(path))

    sample_hits: Counter[str] = Counter()
    sample_genes: dict[str, set[str]] = defaultdict(set)
    gene_hits: Counter[str] = Counter()
    class_hits: Counter[str] = Counter()
    reference_databases: set[str] = set()
    reference_versions: set[str] = set()
    identity_values: list[float] = []
    coverage_values: list[float] = []

    for row in ham_rows:
        sample = row.get("input_file_name") or row.get("#FILE") or row.get("FILE") or "unknown"
        gene = row.get("gene_symbol") or row.get("GENE") or row.get("Gene") or "unknown"
        sample_hits[sample] += 1
        sample_genes[sample].add(gene)
        gene_hits[gene] += 1
        for cls in split_classes(row.get("drug_class") or row.get("RESISTANCE") or row.get("Class") or ""):
            class_hits[cls] += 1
        if row.get("reference_database_name"):
            reference_databases.add(row["reference_database_name"])
        if row.get("reference_database_version"):
            reference_versions.add(row["reference_database_version"])
        identity = safe_float(row.get("sequence_identity") or row.get("%IDENTITY") or "")
        coverage = safe_float(row.get("coverage_percentage") or row.get("%COVERAGE") or "")
        if identity is not None:
            identity_values.append(identity)
        if coverage is not None:
            coverage_values.append(coverage)

    raw_hit_count = sum(len(rows) for rows in raw_rows_by_sample.values())
    ham_hit_count = len(ham_rows)
    unique_genes = set(gene_hits)
    status = "PASS_WITH_LIMITATIONS" if ham_hit_count > 0 else "NO_HITS"

    sample_summary = [
        {
            "sample": sample,
            "raw_abricate_hits": len(raw_rows_by_sample.get(sample, [])),
            "hamronized_hits": sample_hits.get(sample, 0),
            "unique_gene_symbols": len(sample_genes.get(sample, set())),
        }
        for sample in sorted(set(raw_rows_by_sample) | set(sample_hits))
    ]
    class_summary = [
        {"drug_class": cls, "hit_memberships": count}
        for cls, count in sorted(class_hits.items(), key=lambda item: (-item[1], item[0]))
    ]
    gene_summary = [
        {"gene_symbol": gene, "hits": count}
        for gene, count in sorted(gene_hits.items(), key=lambda item: (-item[1], item[0]))
    ]

    summary = {
        "status": status,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project": args.project,
        "pipeline": "nf-core/funcscan",
        "pipeline_version": args.pipeline_version,
        "database_label": args.database_label,
        "result_dir": str(args.result_dir.resolve()),
        "raw_abricate_files": [str(path.resolve()) for path in raw_files],
        "hamronized_files": [str(path.resolve()) for path in hamronized_files],
        "hamronization_combined_report": str(combined.resolve()) if combined.exists() else "",
        "raw_abricate_hits": raw_hit_count,
        "hamronized_hits": ham_hit_count,
        "unique_gene_symbols": len(unique_genes),
        "samples": len(sample_summary),
        "reference_database_name": sorted(reference_databases),
        "reference_database_version": sorted(reference_versions),
        "min_sequence_identity": min(identity_values) if identity_values else None,
        "max_sequence_identity": max(identity_values) if identity_values else None,
        "min_coverage_percentage": min(coverage_values) if coverage_values else None,
        "max_coverage_percentage": max(coverage_values) if coverage_values else None,
        "sample_summary_tsv": str((args.outdir / "sample_summary.tsv").resolve()),
        "class_summary_tsv": str((args.outdir / "class_summary.tsv").resolve()),
        "gene_summary_tsv": str((args.outdir / "gene_summary.tsv").resolve()),
        "limitations": [
            "This summarizes database hits from assembled contigs; it does not prove phenotype, expression, host attribution, or environmental risk.",
            "Different ABRicate subdatabases can change gene names, hit counts, class labels, and false-positive/false-negative behavior.",
            "HAMRONization can normalize fields differently from raw ABRicate output, so raw and HAMRONized hit counts are both reported.",
        ],
    }

    (args.outdir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    write_tsv(
        args.outdir / "sample_summary.tsv",
        sample_summary,
        ["sample", "raw_abricate_hits", "hamronized_hits", "unique_gene_symbols"],
    )
    write_tsv(args.outdir / "class_summary.tsv", class_summary, ["drug_class", "hit_memberships"])
    write_tsv(args.outdir / "gene_summary.tsv", gene_summary, ["gene_symbol", "hits"])

    with (args.outdir / "summary.md").open("w") as handle:
        handle.write(f"# {args.project} ABRicate {args.database_label} Summary\n\n")
        handle.write(f"Status: `{status}`\n\n")
        handle.write(f"Result directory: `{args.result_dir}`\n\n")
        handle.write(f"Raw ABRicate hits: `{raw_hit_count}`\n\n")
        handle.write(f"HAMRONized hits: `{ham_hit_count}`\n\n")
        handle.write(f"Unique gene symbols: `{len(unique_genes)}`\n\n")
        handle.write("## Sample Summary\n\n")
        handle.write("| Sample | Raw hits | HAMRONized hits | Unique genes |\n")
        handle.write("| --- | ---: | ---: | ---: |\n")
        for row in sample_summary:
            handle.write(
                f"| `{row['sample']}` | {row['raw_abricate_hits']} | {row['hamronized_hits']} | {row['unique_gene_symbols']} |\n"
            )
        handle.write("\n## Top Classes\n\n")
        if class_summary:
            handle.write("| Drug class | Hit memberships |\n")
            handle.write("| --- | ---: |\n")
            for row in class_summary[:20]:
                handle.write(f"| `{row['drug_class']}` | {row['hit_memberships']} |\n")
        else:
            handle.write("No drug-class labels were present in the summarized rows.\n")
        handle.write("\n## Top Genes\n\n")
        handle.write("| Gene symbol | Hits |\n")
        handle.write("| --- | ---: |\n")
        for row in gene_summary[:20]:
            handle.write(f"| `{row['gene_symbol']}` | {row['hits']} |\n")
        handle.write("\n## Limitations\n\n")
        for limitation in summary["limitations"]:
            handle.write(f"- {limitation}\n")

    print(json.dumps({"status": status, "hamronized_hits": ham_hit_count, "unique_gene_symbols": len(unique_genes)}, indent=2))
    return 0 if status in {"PASS_WITH_LIMITATIONS", "NO_HITS"} else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Compare an nf-core/ampliseq run against directional manuscript claims.

This script is intentionally small and dependency-free. It is not a replacement
for full statistical analysis; it produces bounded, auditable direction checks
from ASV counts, taxonomy, and metadata.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path


TAXONOMY_EXCLUDE_TERMS = ("chloroplast", "mitochondria")
REPORT_RANKS = ("Phylum", "Family", "Genus")
RANK_ORDER = ("Kingdom", "Phylum", "Class", "Order", "Family", "Genus", "Species")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a directional manuscript comparison report from nf-core/ampliseq outputs."
    )
    parser.add_argument("--asv-table", required=True, type=Path, help="ASV count table from nf-core/ampliseq.")
    parser.add_argument("--taxonomy", required=True, type=Path, help="ASV taxonomy TSV from nf-core/ampliseq.")
    parser.add_argument("--metadata", required=True, type=Path, help="Metadata TSV with sampleID and group columns.")
    parser.add_argument("--outdir", required=True, type=Path, help="Output report directory.")
    parser.add_argument("--project", required=True, help="Project identifier.")
    parser.add_argument("--paper-title", required=True, help="Manuscript title.")
    parser.add_argument("--doi", required=True, help="Manuscript DOI.")
    parser.add_argument("--bioproject", required=True, help="Primary public data accession.")
    parser.add_argument("--pipeline", default="nf-core/ampliseq", help="Pipeline name.")
    parser.add_argument("--pipeline-version", required=True, help="Pipeline release used.")
    parser.add_argument("--taxonomy-database", required=True, help="Taxonomy database/version used.")
    parser.add_argument("--group-a", required=True, help="Reference group for comparison.")
    parser.add_argument("--group-b", required=True, help="Test group for comparison.")
    parser.add_argument(
        "--expected-lower-alpha-in",
        choices=["group-a", "group-b"],
        default="",
        help="Which group the paper expects to have lower alpha diversity. Omit if the paper does not make a directional alpha claim.",
    )
    parser.add_argument(
        "--expected-up-in-b",
        default="",
        help="Comma-separated genus names expected to be higher in group B than group A. Alias for --expected-up-in-b-genus.",
    )
    parser.add_argument(
        "--expected-down-in-b",
        default="",
        help="Comma-separated genus names expected to be lower in group B than group A. Alias for --expected-down-in-b-genus.",
    )
    parser.add_argument("--expected-up-in-b-phylum", default="", help="Comma-separated phyla expected to be higher in group B.")
    parser.add_argument("--expected-down-in-b-phylum", default="", help="Comma-separated phyla expected to be lower in group B.")
    parser.add_argument("--expected-up-in-b-family", default="", help="Comma-separated families expected to be higher in group B.")
    parser.add_argument("--expected-down-in-b-family", default="", help="Comma-separated families expected to be lower in group B.")
    parser.add_argument("--expected-up-in-b-genus", default="", help="Comma-separated genera expected to be higher in group B.")
    parser.add_argument("--expected-down-in-b-genus", default="", help="Comma-separated genera expected to be lower in group B.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing report files.")
    return parser.parse_args()


def require_file(path: Path) -> None:
    if not path.exists():
        raise SystemExit(f"ERROR: Required file does not exist: {path}")
    if path.stat().st_size == 0:
        raise SystemExit(f"ERROR: Required file is empty: {path}")


def split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def read_metadata(path: Path) -> dict[str, dict[str, str]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if not reader.fieldnames or "sampleID" not in reader.fieldnames or "group" not in reader.fieldnames:
            raise SystemExit("ERROR: metadata must contain sampleID and group columns")
        rows = {}
        for row in reader:
            sample = row.get("sampleID", "").strip()
            group = row.get("group", "").strip()
            if sample and group:
                rows[sample] = row
    if not rows:
        raise SystemExit("ERROR: metadata contains no usable sampleID/group rows")
    return rows


def read_taxonomy(path: Path) -> dict[str, dict[str, str]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if not reader.fieldnames or "ASV_ID" not in reader.fieldnames:
            raise SystemExit("ERROR: taxonomy table must contain ASV_ID")
        taxonomy = {}
        for row in reader:
            asv_id = row.get("ASV_ID", "").strip()
            if asv_id:
                taxonomy[asv_id] = {key: (value or "").strip() for key, value in row.items()}
    if not taxonomy:
        raise SystemExit("ERROR: taxonomy table contains no ASVs")
    return taxonomy


def is_excluded_taxonomy(tax: dict[str, str]) -> bool:
    joined = " ".join(tax.get(rank, "") for rank in ("Kingdom", "Phylum", "Class", "Order", "Family", "Genus", "Species"))
    joined_lower = joined.lower()
    return any(term in joined_lower for term in TAXONOMY_EXCLUDE_TERMS)


def taxon_label(tax: dict[str, str], rank: str) -> str:
    if rank not in RANK_ORDER:
        raise SystemExit(f"ERROR: Unsupported taxonomy rank: {rank}")
    value = tax.get(rank, "").strip()
    if value:
        return value
    rank_index = RANK_ORDER.index(rank)
    for parent_rank in reversed(RANK_ORDER[:rank_index]):
        parent = tax.get(parent_rank, "").strip()
        if parent:
            return f"{parent}_unclassified_{rank.lower()}"
    return f"Unassigned_{rank}"


def genus_label(tax: dict[str, str]) -> str:
    return taxon_label(tax, "Genus")


def read_asv_counts(path: Path, samples: set[str], taxonomy: dict[str, dict[str, str]]) -> tuple[list[str], dict[str, dict[str, int]]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if not reader.fieldnames or "ASV_ID" not in reader.fieldnames:
            raise SystemExit("ERROR: ASV table must contain ASV_ID")
        ordered_samples = [sample for sample in reader.fieldnames if sample != "ASV_ID" and sample in samples]
        if not ordered_samples:
            raise SystemExit("ERROR: ASV table and metadata share no sample IDs")

        counts: dict[str, dict[str, int]] = {sample: {} for sample in ordered_samples}
        for row in reader:
            asv_id = row.get("ASV_ID", "").strip()
            tax = taxonomy.get(asv_id, {})
            if not asv_id or is_excluded_taxonomy(tax):
                continue
            for sample in ordered_samples:
                raw = (row.get(sample) or "0").strip()
                try:
                    count = int(float(raw))
                except ValueError:
                    raise SystemExit(f"ERROR: Non-numeric count for ASV {asv_id}, sample {sample}: {raw}")
                if count > 0:
                    counts[sample][asv_id] = count
    return ordered_samples, counts


def shannon(counts: dict[str, int]) -> float:
    total = sum(counts.values())
    if total <= 0:
        return 0.0
    value = 0.0
    for count in counts.values():
        if count > 0:
            p = count / total
            value -= p * math.log(p)
    return value


def mean(values: list[float]) -> float:
    return statistics.fmean(values) if values else float("nan")


def collapse_rank(
    sample_counts: dict[str, dict[str, int]], taxonomy: dict[str, dict[str, str]], rank: str
) -> dict[str, dict[str, float]]:
    sample_rel: dict[str, dict[str, float]] = {}
    for sample, counts in sample_counts.items():
        taxon_counts: dict[str, int] = defaultdict(int)
        for asv_id, count in counts.items():
            taxon_counts[taxon_label(taxonomy.get(asv_id, {}), rank)] += count
        total = sum(taxon_counts.values())
        sample_rel[sample] = {
            taxon: (count / total if total > 0 else 0.0) for taxon, count in taxon_counts.items()
        }
    return sample_rel


def collapse_genus(
    sample_counts: dict[str, dict[str, int]], taxonomy: dict[str, dict[str, str]]
) -> dict[str, dict[str, float]]:
    return collapse_rank(sample_counts, taxonomy, "Genus")


def group_values(samples: list[str], metadata: dict[str, dict[str, str]], values: dict[str, float]) -> dict[str, list[float]]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for sample in samples:
        grouped[metadata[sample]["group"]].append(values[sample])
    return grouped


def group_taxon_means(
    sample_rel: dict[str, dict[str, float]], samples: list[str], metadata: dict[str, dict[str, str]]
) -> tuple[dict[str, dict[str, float]], list[str]]:
    taxa = sorted({taxon for rel in sample_rel.values() for taxon in rel})
    groups = sorted({metadata[sample]["group"] for sample in samples})
    means: dict[str, dict[str, float]] = {group: {} for group in groups}
    for group in groups:
        group_samples = [sample for sample in samples if metadata[sample]["group"] == group]
        for taxon in taxa:
            means[group][taxon] = mean([sample_rel[sample].get(taxon, 0.0) for sample in group_samples])
    return means, taxa


def group_genus_means(
    sample_rel: dict[str, dict[str, float]], samples: list[str], metadata: dict[str, dict[str, str]]
) -> tuple[dict[str, dict[str, float]], list[str]]:
    return group_taxon_means(sample_rel, samples, metadata)


def bray_curtis(a: dict[str, float], b: dict[str, float]) -> float:
    keys = set(a) | set(b)
    numerator = sum(abs(a.get(key, 0.0) - b.get(key, 0.0)) for key in keys)
    denominator = sum(a.get(key, 0.0) + b.get(key, 0.0) for key in keys)
    return numerator / denominator if denominator else 0.0


def pairwise_distances(
    sample_rel: dict[str, dict[str, float]],
    samples_a: list[str],
    samples_b: list[str],
) -> tuple[list[float], list[float], list[float]]:
    within_a = [
        bray_curtis(sample_rel[left], sample_rel[right])
        for idx, left in enumerate(samples_a)
        for right in samples_a[idx + 1 :]
    ]
    within_b = [
        bray_curtis(sample_rel[left], sample_rel[right])
        for idx, left in enumerate(samples_b)
        for right in samples_b[idx + 1 :]
    ]
    between = [bray_curtis(sample_rel[left], sample_rel[right]) for left in samples_a for right in samples_b]
    return within_a, within_b, between


def status(condition: bool) -> str:
    return "MATCH" if condition else "MISMATCH"


def safe_float(value: float) -> float | None:
    if math.isnan(value):
        return None
    return value


def write_tsv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def append_rank_claims(
    claim_rows: list[dict[str, object]],
    rank: str,
    expected_up_in_b: list[str],
    expected_down_in_b: list[str],
    rank_means: dict[str, dict[str, float]],
    group_a: str,
    group_b: str,
) -> None:
    for taxon in expected_up_in_b:
        a_value = rank_means[group_a].get(taxon, 0.0)
        b_value = rank_means[group_b].get(taxon, 0.0)
        claim_rows.append(
            {
                "claim_type": f"{rank.lower()}_relative_abundance",
                "feature": taxon,
                "expected": f"{group_b} higher",
                "observed": f"{group_b} {'higher' if b_value > a_value else 'not_higher'}",
                "group_a_mean": f"{a_value:.6g}",
                "group_b_mean": f"{b_value:.6g}",
                "delta_group_b_minus_group_a": f"{(b_value - a_value):.6g}",
                "status": status(b_value > a_value),
            }
        )

    for taxon in expected_down_in_b:
        a_value = rank_means[group_a].get(taxon, 0.0)
        b_value = rank_means[group_b].get(taxon, 0.0)
        claim_rows.append(
            {
                "claim_type": f"{rank.lower()}_relative_abundance",
                "feature": taxon,
                "expected": f"{group_b} lower",
                "observed": f"{group_b} {'lower' if b_value < a_value else 'not_lower'}",
                "group_a_mean": f"{a_value:.6g}",
                "group_b_mean": f"{b_value:.6g}",
                "delta_group_b_minus_group_a": f"{(b_value - a_value):.6g}",
                "status": status(b_value < a_value),
            }
        )


def main() -> int:
    args = parse_args()
    require_file(args.asv_table)
    require_file(args.taxonomy)
    require_file(args.metadata)

    args.outdir.mkdir(parents=True, exist_ok=True)
    planned_outputs = [
        args.outdir / "comparison_summary.json",
        args.outdir / "comparison_summary.md",
        args.outdir / "claim_checks.tsv",
        args.outdir / "group_mean_genus_relative_abundance.tsv",
        args.outdir / "group_mean_phylum_relative_abundance.tsv",
        args.outdir / "group_mean_family_relative_abundance.tsv",
        args.outdir / "group_mean_rank_relative_abundance.tsv",
        args.outdir / "sample_alpha_diversity.tsv",
        args.outdir / "top_genera_by_group.tsv",
        args.outdir / "top_taxa_by_group.tsv",
    ]
    if not args.force:
        existing = [path for path in planned_outputs if path.exists()]
        if existing:
            raise SystemExit("ERROR: Output files already exist; use --force to overwrite: " + ", ".join(map(str, existing)))

    metadata = read_metadata(args.metadata)
    taxonomy = read_taxonomy(args.taxonomy)
    samples, sample_counts = read_asv_counts(args.asv_table, set(metadata), taxonomy)
    groups = sorted({metadata[sample]["group"] for sample in samples})
    for group in (args.group_a, args.group_b):
        if group not in groups:
            raise SystemExit(f"ERROR: Requested group '{group}' was not found in metadata/ASV overlap")

    shannon_by_sample = {sample: shannon(counts) for sample, counts in sample_counts.items()}
    sample_rel_by_rank = {rank: collapse_rank(sample_counts, taxonomy, rank) for rank in REPORT_RANKS}
    rank_means: dict[str, dict[str, dict[str, float]]] = {}
    rank_taxa: dict[str, list[str]] = {}
    for rank in REPORT_RANKS:
        rank_means[rank], rank_taxa[rank] = group_taxon_means(sample_rel_by_rank[rank], samples, metadata)
    sample_rel = sample_rel_by_rank["Genus"]
    genus_means = rank_means["Genus"]
    genera = rank_taxa["Genus"]

    samples_a = [sample for sample in samples if metadata[sample]["group"] == args.group_a]
    samples_b = [sample for sample in samples if metadata[sample]["group"] == args.group_b]
    within_a, within_b, between = pairwise_distances(sample_rel, samples_a, samples_b)

    shannon_grouped = group_values(samples, metadata, shannon_by_sample)
    mean_a = mean(shannon_grouped[args.group_a])
    mean_b = mean(shannon_grouped[args.group_b])
    expected_lower_group = ""
    observed_lower_group = args.group_a if mean_a < mean_b else args.group_b

    claim_rows: list[dict[str, object]] = []
    if args.expected_lower_alpha_in:
        expected_lower_group = args.group_a if args.expected_lower_alpha_in == "group-a" else args.group_b
        claim_rows.append(
            {
                "claim_type": "alpha_diversity",
                "feature": "Shannon",
                "expected": f"{expected_lower_group} lower",
                "observed": f"{observed_lower_group} lower",
                "group_a_mean": f"{mean_a:.6g}",
                "group_b_mean": f"{mean_b:.6g}",
                "delta_group_b_minus_group_a": f"{(mean_b - mean_a):.6g}",
                "status": status(observed_lower_group == expected_lower_group),
            }
        )

    append_rank_claims(
        claim_rows,
        "Phylum",
        split_csv(args.expected_up_in_b_phylum),
        split_csv(args.expected_down_in_b_phylum),
        rank_means["Phylum"],
        args.group_a,
        args.group_b,
    )
    append_rank_claims(
        claim_rows,
        "Family",
        split_csv(args.expected_up_in_b_family),
        split_csv(args.expected_down_in_b_family),
        rank_means["Family"],
        args.group_a,
        args.group_b,
    )
    append_rank_claims(
        claim_rows,
        "Genus",
        list(dict.fromkeys(split_csv(args.expected_up_in_b) + split_csv(args.expected_up_in_b_genus))),
        list(dict.fromkeys(split_csv(args.expected_down_in_b) + split_csv(args.expected_down_in_b_genus))),
        genus_means,
        args.group_a,
        args.group_b,
    )

    within_mean = mean(within_a + within_b)
    between_mean = mean(between)
    claim_rows.append(
        {
            "claim_type": "beta_diversity",
            "feature": "Bray-Curtis group separation",
            "expected": f"{args.group_a} vs {args.group_b} separated",
            "observed": "between-group distance greater than within-group mean"
            if between_mean > within_mean
            else "between-group distance not greater than within-group mean",
            "group_a_mean": f"within_{args.group_a}={mean(within_a):.6g}",
            "group_b_mean": f"within_{args.group_b}={mean(within_b):.6g}",
            "delta_group_b_minus_group_a": f"between_minus_within={between_mean - within_mean:.6g}",
            "status": status(between_mean > within_mean),
        }
    )

    wide_rows_by_rank: dict[str, list[dict[str, object]]] = {}
    rank_mean_rows: list[dict[str, object]] = []
    top_taxa_rows: list[dict[str, object]] = []
    for taxonomic_rank in REPORT_RANKS:
        column_name = taxonomic_rank.lower()
        wide_rows: list[dict[str, object]] = []
        for taxon in rank_taxa[taxonomic_rank]:
            wide_row: dict[str, object] = {column_name: taxon}
            long_row: dict[str, object] = {"rank": taxonomic_rank, "taxon": taxon}
            for group in groups:
                value = rank_means[taxonomic_rank][group].get(taxon, 0.0)
                wide_row[group] = f"{value:.8g}"
                long_row[group] = f"{value:.8g}"
            wide_rows.append(wide_row)
            rank_mean_rows.append(long_row)
        wide_rows_by_rank[taxonomic_rank] = wide_rows

        for group in groups:
            top = sorted(rank_means[taxonomic_rank][group].items(), key=lambda item: item[1], reverse=True)[:20]
            for position, (taxon, rel_abundance) in enumerate(top, start=1):
                top_taxa_rows.append(
                    {
                        "taxonomic_rank": taxonomic_rank,
                        "group": group,
                        "position": position,
                        "taxon": taxon,
                        "mean_relative_abundance": f"{rel_abundance:.8g}",
                    }
                )

    group_mean_rows = wide_rows_by_rank["Genus"]
    phylum_mean_rows = wide_rows_by_rank["Phylum"]
    family_mean_rows = wide_rows_by_rank["Family"]
    top_rows = [
        {
            "group": row["group"],
            "rank": row["position"],
            "genus": row["taxon"],
            "mean_relative_abundance": row["mean_relative_abundance"],
        }
        for row in top_taxa_rows
        if row["taxonomic_rank"] == "Genus"
    ]

    alpha_rows = [
        {
            "sampleID": sample,
            "group": metadata[sample]["group"],
            "sample_alias": metadata[sample].get("sample_alias", ""),
            "total_filtered_asv_reads": sum(sample_counts[sample].values()),
            "shannon": f"{shannon_by_sample[sample]:.8g}",
        }
        for sample in samples
    ]

    write_tsv(
        args.outdir / "claim_checks.tsv",
        claim_rows,
        ["claim_type", "feature", "expected", "observed", "group_a_mean", "group_b_mean", "delta_group_b_minus_group_a", "status"],
    )
    write_tsv(args.outdir / "sample_alpha_diversity.tsv", alpha_rows, list(alpha_rows[0].keys()))
    write_tsv(args.outdir / "group_mean_genus_relative_abundance.tsv", group_mean_rows, ["genus", *groups])
    write_tsv(args.outdir / "group_mean_phylum_relative_abundance.tsv", phylum_mean_rows, ["phylum", *groups])
    write_tsv(args.outdir / "group_mean_family_relative_abundance.tsv", family_mean_rows, ["family", *groups])
    write_tsv(args.outdir / "group_mean_rank_relative_abundance.tsv", rank_mean_rows, ["rank", "taxon", *groups])
    write_tsv(args.outdir / "top_genera_by_group.tsv", top_rows, ["group", "rank", "genus", "mean_relative_abundance"])
    write_tsv(
        args.outdir / "top_taxa_by_group.tsv",
        top_taxa_rows,
        ["taxonomic_rank", "group", "position", "taxon", "mean_relative_abundance"],
    )

    summary = {
        "project": args.project,
        "paper_title": args.paper_title,
        "doi": args.doi,
        "bioproject": args.bioproject,
        "pipeline": args.pipeline,
        "pipeline_version": args.pipeline_version,
        "taxonomy_database": args.taxonomy_database,
        "group_a": args.group_a,
        "group_b": args.group_b,
        "samples_used": len(samples),
        "group_counts": {group: sum(1 for sample in samples if metadata[sample]["group"] == group) for group in groups},
        "asv_table": str(args.asv_table),
        "taxonomy": str(args.taxonomy),
        "metadata": str(args.metadata),
        "alpha_diversity": {
            "metric": "Shannon from filtered ASV counts",
            "group_a_mean": safe_float(mean_a),
            "group_b_mean": safe_float(mean_b),
            "expected_lower_group": expected_lower_group or None,
            "observed_lower_group": observed_lower_group,
        },
        "rank_outputs": {rank: len(rank_taxa[rank]) for rank in REPORT_RANKS},
        "bray_curtis": {
            "within_group_a_mean": safe_float(mean(within_a)),
            "within_group_b_mean": safe_float(mean(within_b)),
            "within_combined_mean": safe_float(within_mean),
            "between_group_mean": safe_float(between_mean),
        },
        "claim_status_counts": {
            "MATCH": sum(1 for row in claim_rows if row["status"] == "MATCH"),
            "MISMATCH": sum(1 for row in claim_rows if row["status"] == "MISMATCH"),
        },
        "limitations": [
            "This is a directional reproduction check, not a formal statistical reanalysis.",
            "ASV, OTU, taxonomy database, and rank-name differences can make directional taxon claims partly non-equivalent across studies.",
            "Claims not encoded as expected direction flags are computed where possible but not scored as matches or mismatches.",
            "Host phenotype, metabolomics, immune, and other non-amplicon claims are outside this amplicon-only check unless separate inputs are provided.",
        ],
    }

    with (args.outdir / "comparison_summary.json").open("w") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True)
        handle.write("\n")

    matches = summary["claim_status_counts"]["MATCH"]
    mismatches = summary["claim_status_counts"]["MISMATCH"]
    md_lines = [
        f"# Real Manuscript Amplicon Reproduction: {args.project}",
        "",
        f"- Paper: {args.paper_title}",
        f"- DOI: {args.doi}",
        f"- Public data: {args.bioproject}",
        f"- Pipeline: {args.pipeline} {args.pipeline_version}",
        f"- Taxonomy database: {args.taxonomy_database}",
        f"- Comparison: {args.group_b} versus {args.group_a}",
        f"- Samples used: {len(samples)}",
        f"- Direction checks: {matches} match, {mismatches} mismatch",
        "",
        "## Claim Checks",
        "",
        "| Claim | Feature | Expected | Observed | Status |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in claim_rows:
        md_lines.append(f"| {row['claim_type']} | {row['feature']} | {row['expected']} | {row['observed']} | {row['status']} |")
    md_lines.extend(
        [
            "",
            "## Key Numeric Summaries",
            "",
            f"- Shannon mean, {args.group_a}: {mean_a:.4f}",
            f"- Shannon mean, {args.group_b}: {mean_b:.4f}",
            f"- Bray-Curtis mean within {args.group_a}: {mean(within_a):.4f}",
            f"- Bray-Curtis mean within {args.group_b}: {mean(within_b):.4f}",
            f"- Bray-Curtis mean between groups: {between_mean:.4f}",
            "",
            "## Limitations",
            "",
        ]
    )
    md_lines.extend(f"- {item}" for item in summary["limitations"])
    md_lines.append("")
    (args.outdir / "comparison_summary.md").write_text("\n".join(md_lines))

    print(json.dumps({"status": "PASS_WITH_LIMITATIONS", **summary["claim_status_counts"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

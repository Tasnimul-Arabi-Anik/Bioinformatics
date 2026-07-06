#!/usr/bin/env python3
"""Compare nf-core/taxprofiler phylum profiles to a paper claim.

This is a bounded reproduction helper, not a full ecological statistics suite.
It parses Kraken2 report files or MetaPhlAn profile files, builds phylum-level
relative abundance tables, checks whether dominant phyla and HC/MCI overlap
claims are directionally consistent, and writes small audit-friendly figures.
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


COLORS = [
    "#4c78a8",
    "#f58518",
    "#54a24b",
    "#e45756",
    "#72b7b2",
    "#b279a2",
    "#ff9da6",
    "#9d755d",
    "#bab0ab",
    "#5f8f3f",
    "#6b6ecf",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create phylum-level overlap and dominant-taxa reports from nf-core/taxprofiler taxonomy outputs."
    )
    parser.add_argument("--result-dir", required=True, type=Path, help="nf-core/taxprofiler result directory.")
    parser.add_argument(
        "--profile-format",
        choices=["kraken2", "metaphlan"],
        default="kraken2",
        help="Taxonomic profile format to parse from result-dir.",
    )
    parser.add_argument("--metadata", required=True, type=Path, help="Metadata TSV with sampleID and group columns.")
    parser.add_argument("--outdir", required=True, type=Path, help="Output report directory.")
    parser.add_argument("--project", required=True, help="Project/reproduction identifier.")
    parser.add_argument("--paper-title", required=True, help="Manuscript title.")
    parser.add_argument("--doi", required=True, help="Manuscript DOI.")
    parser.add_argument("--bioproject", required=True, help="Primary public data accession.")
    parser.add_argument("--pipeline-version", required=True, help="nf-core/taxprofiler release used.")
    parser.add_argument("--database", required=True, help="Taxonomic database/version used.")
    parser.add_argument("--group-a", required=True, help="Reference group, e.g. healthy_control.")
    parser.add_argument("--group-b", required=True, help="Comparison group, e.g. mci.")
    parser.add_argument(
        "--expected-dominant-phyla",
        default="Bacillota|Firmicutes,Bacteroidota|Bacteroidetes,Pseudomonadota|Proteobacteria,Actinomycetota|Actinobacteria",
        help="Comma-separated alias groups expected among top phyla, e.g. Bacillota|Firmicutes.",
    )
    parser.add_argument("--top-n", type=int, default=10, help="Top phyla used for dominant-phyla checks and figures.")
    parser.add_argument(
        "--overlap-delta-threshold",
        type=float,
        default=0.10,
        help="Treat HC/MCI overlap as matched if between-group Bray-Curtis mean is within this amount of within-group mean.",
    )
    parser.add_argument(
        "--min-unclassified-fraction",
        type=float,
        default=0.05,
        help="Minimum mean unclassified fraction for the paper's unassigned-read limitation to be considered observed.",
    )
    parser.add_argument("--force", action="store_true", help="Overwrite existing report files.")
    return parser.parse_args()


def require_file(path: Path) -> None:
    if not path.exists():
        raise SystemExit(f"ERROR: Required file does not exist: {path}")
    if path.stat().st_size == 0:
        raise SystemExit(f"ERROR: Required file is empty: {path}")


def read_metadata(path: Path) -> dict[str, dict[str, str]]:
    require_file(path)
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


def sample_from_path(path: Path, sample_ids: set[str]) -> str:
    text = str(path)
    for sample in sorted(sample_ids, key=len, reverse=True):
        if sample in text:
            return sample
    return ""


def parse_kraken_report(path: Path) -> tuple[dict[str, int], float | None]:
    phylum_counts: dict[str, int] = defaultdict(int)
    unclassified_fraction: float | None = None
    with path.open(errors="replace") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 6:
                continue
            try:
                percent = float(parts[0].strip())
                clade_reads = int(parts[1].strip())
            except ValueError:
                continue
            rank = parts[3].strip()
            name = parts[5].strip()
            if rank == "U" or name.lower() == "unclassified":
                unclassified_fraction = percent / 100.0
            if rank == "P" and name:
                phylum_counts[name] += clade_reads
    return dict(phylum_counts), unclassified_fraction


def parse_metaphlan_profile(path: Path) -> dict[str, float]:
    phylum_relative: dict[str, float] = defaultdict(float)
    with path.open(errors="replace") as handle:
        for line in handle:
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3:
                continue
            clade = parts[0].strip()
            try:
                relative_abundance = float(parts[2].strip()) / 100.0
            except ValueError:
                continue
            levels = clade.split("|")
            if len(levels) != 2 or not levels[1].startswith("p__"):
                continue
            phylum = levels[1].removeprefix("p__").strip()
            if phylum and relative_abundance > 0:
                phylum_relative[phylum] += relative_abundance

    total = sum(phylum_relative.values())
    if total <= 0:
        return {}
    return {taxon: value / total for taxon, value in phylum_relative.items()}


def find_kraken_reports(result_dir: Path, sample_ids: set[str]) -> tuple[dict[str, Path], list[str]]:
    reports: dict[str, Path] = {}
    skipped: list[str] = []
    for path in result_dir.rglob("*"):
        if not path.is_file() or path.stat().st_size == 0:
            continue
        lower = path.name.lower()
        if "kraken" not in lower or "report" not in lower:
            continue
        if any(lower.endswith(ext) for ext in [".html", ".json", ".png", ".svg", ".zip", ".gz"]):
            continue
        sample = sample_from_path(path, sample_ids)
        if not sample:
            skipped.append(str(path))
            continue
        if sample not in reports:
            reports[sample] = path
    return reports, skipped


def find_metaphlan_profiles(result_dir: Path, sample_ids: set[str]) -> tuple[dict[str, Path], list[str]]:
    profiles: dict[str, Path] = {}
    skipped: list[str] = []
    for path in result_dir.rglob("*metaphlan_profile.txt"):
        if not path.is_file() or path.stat().st_size == 0:
            continue
        sample = sample_from_path(path, sample_ids)
        if not sample:
            skipped.append(str(path))
            continue
        if sample not in profiles:
            profiles[sample] = path
    return profiles, skipped


def normalize_counts(counts: dict[str, int]) -> dict[str, float]:
    total = sum(counts.values())
    if total <= 0:
        return {}
    return {taxon: count / total for taxon, count in counts.items() if count > 0}


def mean(values: list[float]) -> float:
    return statistics.fmean(values) if values else float("nan")


def safe_float(value: float) -> float | None:
    return None if math.isnan(value) else value


def bray_curtis(a: dict[str, float], b: dict[str, float]) -> float:
    keys = set(a) | set(b)
    numerator = sum(abs(a.get(key, 0.0) - b.get(key, 0.0)) for key in keys)
    denominator = sum(a.get(key, 0.0) + b.get(key, 0.0) for key in keys)
    return numerator / denominator if denominator else 0.0


def pairwise_distances(sample_rel: dict[str, dict[str, float]], samples_a: list[str], samples_b: list[str]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for idx, left in enumerate(samples_a):
        for right in samples_a[idx + 1 :]:
            rows.append({"comparison": "within_group_a", "sample_a": left, "sample_b": right, "distance": bray_curtis(sample_rel[left], sample_rel[right])})
    for idx, left in enumerate(samples_b):
        for right in samples_b[idx + 1 :]:
            rows.append({"comparison": "within_group_b", "sample_a": left, "sample_b": right, "distance": bray_curtis(sample_rel[left], sample_rel[right])})
    for left in samples_a:
        for right in samples_b:
            rows.append({"comparison": "between_groups", "sample_a": left, "sample_b": right, "distance": bray_curtis(sample_rel[left], sample_rel[right])})
    return rows


def norm_name(value: str) -> str:
    return "".join(ch for ch in value.lower() if ch.isalnum())


def parse_alias_groups(value: str) -> list[list[str]]:
    groups = []
    for item in value.split(","):
        aliases = [alias.strip() for alias in item.split("|") if alias.strip()]
        if aliases:
            groups.append(aliases)
    return groups


def write_tsv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def group_means(sample_rel: dict[str, dict[str, float]], samples: list[str], metadata: dict[str, dict[str, str]]) -> dict[str, dict[str, float]]:
    taxa = sorted({taxon for rel in sample_rel.values() for taxon in rel})
    groups = sorted({metadata[sample]["group"] for sample in samples})
    means: dict[str, dict[str, float]] = {group: {} for group in groups}
    for group in groups:
        group_samples = [sample for sample in samples if metadata[sample]["group"] == group]
        for taxon in taxa:
            means[group][taxon] = mean([sample_rel[sample].get(taxon, 0.0) for sample in group_samples])
    return means


def stacked_bar_svg(path: Path, group_mean: dict[str, dict[str, float]], taxa: list[str]) -> None:
    width = 920
    height = 240 + 22 * len(taxa)
    margin_left = 130
    bar_width = 610
    y = 42
    groups = list(group_mean)
    rows = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="20" y="26" font-family="Arial" font-size="18" font-weight="700">Group mean phylum composition</text>',
    ]
    color_map = {taxon: COLORS[idx % len(COLORS)] for idx, taxon in enumerate(taxa)}
    for group in groups:
        rows.append(f'<text x="20" y="{y + 18}" font-family="Arial" font-size="13">{group}</text>')
        x = margin_left
        for taxon in taxa:
            value = group_mean[group].get(taxon, 0.0)
            w = value * bar_width
            rows.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="28" fill="{color_map[taxon]}"/>')
            x += w
        rows.append(f'<rect x="{margin_left}" y="{y}" width="{bar_width}" height="28" fill="none" stroke="#333" stroke-width="0.8"/>')
        y += 46
    legend_y = y + 10
    for idx, taxon in enumerate(taxa):
        ly = legend_y + idx * 20
        rows.append(f'<rect x="20" y="{ly - 11}" width="12" height="12" fill="{color_map[taxon]}"/>')
        rows.append(f'<text x="40" y="{ly}" font-family="Arial" font-size="12">{taxon}</text>')
    rows.append("</svg>")
    path.write_text("\n".join(rows) + "\n")


def distance_svg(path: Path, values: dict[str, float]) -> None:
    width = 720
    height = 260
    margin_left = 150
    bar_width = 430
    rows = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="20" y="30" font-family="Arial" font-size="18" font-weight="700">Bray-Curtis distance summary</text>',
    ]
    y = 72
    for idx, (label, value) in enumerate(values.items()):
        w = 0.0 if math.isnan(value) else max(0.0, min(1.0, value)) * bar_width
        color = COLORS[idx % len(COLORS)]
        rows.append(f'<text x="20" y="{y + 18}" font-family="Arial" font-size="13">{label}</text>')
        rows.append(f'<rect x="{margin_left}" y="{y}" width="{w:.1f}" height="26" fill="{color}"/>')
        rows.append(f'<rect x="{margin_left}" y="{y}" width="{bar_width}" height="26" fill="none" stroke="#333" stroke-width="0.8"/>')
        rows.append(f'<text x="{margin_left + bar_width + 12}" y="{y + 18}" font-family="Arial" font-size="13">{value:.4f}</text>')
        y += 48
    rows.append("</svg>")
    path.write_text("\n".join(rows) + "\n")


def main() -> int:
    args = parse_args()
    if not args.result_dir.exists():
        raise SystemExit(f"ERROR: Result directory does not exist: {args.result_dir}")
    metadata = read_metadata(args.metadata)
    args.outdir.mkdir(parents=True, exist_ok=True)
    planned = [
        args.outdir / "comparison_summary.json",
        args.outdir / "comparison_summary.md",
        args.outdir / "claim_checks.tsv",
        args.outdir / "sample_phylum_relative_abundance.tsv",
        args.outdir / "group_mean_phylum_relative_abundance.tsv",
        args.outdir / "top_phyla_by_group.tsv",
        args.outdir / "bray_curtis_distances.tsv",
        args.outdir / "unclassified_fraction.tsv",
        args.outdir / "group_mean_phylum_composition.svg",
        args.outdir / "bray_curtis_distance_summary.svg",
    ]
    if not args.force:
        existing = [path for path in planned if path.exists()]
        if existing:
            raise SystemExit("ERROR: Output files already exist; use --force to overwrite: " + ", ".join(map(str, existing)))

    if args.profile_format == "kraken2":
        profiles, skipped = find_kraken_reports(args.result_dir, set(metadata))
        source_column = "kraken2_report"
        missing_label = "Kraken2 report files"
    else:
        profiles, skipped = find_metaphlan_profiles(args.result_dir, set(metadata))
        source_column = "metaphlan_profile"
        missing_label = "MetaPhlAn profile files"

    missing = sorted(set(metadata) - set(profiles))
    if missing:
        raise SystemExit(f"ERROR: Missing {missing_label} for samples: " + ", ".join(missing[:20]))

    sample_counts: dict[str, dict[str, int]] = {}
    sample_rel: dict[str, dict[str, float]] = {}
    unclassified_rows: list[dict[str, object]] = []
    for sample, profile_path in sorted(profiles.items()):
        if args.profile_format == "kraken2":
            counts, unclassified = parse_kraken_report(profile_path)
            if not counts:
                raise SystemExit(f"ERROR: No phylum-level Kraken2 counts parsed for sample {sample}: {profile_path}")
            sample_counts[sample] = counts
            sample_rel[sample] = normalize_counts(counts)
        else:
            unclassified = None
            sample_rel[sample] = parse_metaphlan_profile(profile_path)
            if not sample_rel[sample]:
                raise SystemExit(f"ERROR: No phylum-level MetaPhlAn abundances parsed for sample {sample}: {profile_path}")
        unclassified_rows.append(
            {
                "sampleID": sample,
                "group": metadata[sample]["group"],
                source_column: str(profile_path),
                "unclassified_fraction": "" if unclassified is None else f"{unclassified:.8g}",
            }
        )

    samples = sorted(sample_rel)
    groups = sorted({metadata[sample]["group"] for sample in samples})
    for group in (args.group_a, args.group_b):
        if group not in groups:
            raise SystemExit(f"ERROR: Requested group '{group}' not found in metadata/result overlap")

    means = group_means(sample_rel, samples, metadata)
    overall = {}
    for taxon in sorted({taxon for rel in sample_rel.values() for taxon in rel}):
        overall[taxon] = mean([sample_rel[sample].get(taxon, 0.0) for sample in samples])
    top_taxa = [taxon for taxon, _ in sorted(overall.items(), key=lambda item: item[1], reverse=True)[: args.top_n]]
    figure_taxa = top_taxa + ["Other"]

    figure_means: dict[str, dict[str, float]] = {}
    for group, values in means.items():
        kept_total = sum(values.get(taxon, 0.0) for taxon in top_taxa)
        figure_means[group] = {taxon: values.get(taxon, 0.0) for taxon in top_taxa}
        figure_means[group]["Other"] = max(0.0, 1.0 - kept_total)

    sample_rows: list[dict[str, object]] = []
    for sample in samples:
        row: dict[str, object] = {
            "sampleID": sample,
            "group": metadata[sample]["group"],
            "host_subject_id": metadata[sample].get("host_subject_id", ""),
        }
        for taxon in sorted(overall):
            row[taxon] = f"{sample_rel[sample].get(taxon, 0.0):.8g}"
        sample_rows.append(row)

    group_mean_rows = []
    for taxon in sorted(overall):
        row: dict[str, object] = {"phylum": taxon, "overall_mean": f"{overall[taxon]:.8g}"}
        for group in groups:
            row[group] = f"{means[group].get(taxon, 0.0):.8g}"
        group_mean_rows.append(row)

    top_rows = []
    for group in groups:
        for position, (taxon, value) in enumerate(sorted(means[group].items(), key=lambda item: item[1], reverse=True)[: args.top_n], start=1):
            top_rows.append({"group": group, "rank": position, "phylum": taxon, "mean_relative_abundance": f"{value:.8g}"})

    samples_a = [sample for sample in samples if metadata[sample]["group"] == args.group_a]
    samples_b = [sample for sample in samples if metadata[sample]["group"] == args.group_b]
    distance_rows = pairwise_distances(sample_rel, samples_a, samples_b)
    within_a = [float(row["distance"]) for row in distance_rows if row["comparison"] == "within_group_a"]
    within_b = [float(row["distance"]) for row in distance_rows if row["comparison"] == "within_group_b"]
    between = [float(row["distance"]) for row in distance_rows if row["comparison"] == "between_groups"]
    within_mean = mean(within_a + within_b)
    between_mean = mean(between)
    overlap_delta = between_mean - within_mean

    alias_groups = parse_alias_groups(args.expected_dominant_phyla)
    normalized_top = {norm_name(taxon) for taxon in top_taxa}
    expected_observed = []
    for aliases in alias_groups:
        matched_aliases = [alias for alias in aliases if norm_name(alias) in normalized_top]
        expected_observed.append({"aliases": aliases, "matched": bool(matched_aliases), "matched_aliases": matched_aliases})
    dominant_match_count = sum(1 for item in expected_observed if item["matched"])

    unclassified_values = [
        float(row["unclassified_fraction"])
        for row in unclassified_rows
        if str(row["unclassified_fraction"]).strip()
    ]
    mean_unclassified = mean(unclassified_values)

    claim_rows = [
        {
            "claim_type": "dominant_phyla",
            "feature": "reported common phyla in top phyla",
            "expected": f"at least {min(3, len(alias_groups))} expected alias groups in top {args.top_n}",
            "observed": f"{dominant_match_count}/{len(alias_groups)} expected alias groups observed",
            "metric": json.dumps(expected_observed, sort_keys=True),
            "status": "MATCH" if dominant_match_count >= min(3, len(alias_groups)) else "MISMATCH",
        },
        {
            "claim_type": "beta_diversity",
            "feature": "Bray-Curtis HC/MCI overlap at phylum level",
            "expected": "between-group mean distance close to within-group mean",
            "observed": f"between_minus_within={overlap_delta:.6g}; threshold={args.overlap_delta_threshold:.6g}",
            "metric": f"within_mean={within_mean:.6g}; between_mean={between_mean:.6g}",
            "status": "MATCH" if overlap_delta <= args.overlap_delta_threshold else "MISMATCH",
        },
    ]
    if args.profile_format == "kraken2":
        claim_rows.append(
            {
                "claim_type": "unclassified_reads",
                "feature": "Kraken2 unclassified fraction",
                "expected": f"mean unclassified fraction >= {args.min_unclassified_fraction:.3g}",
                "observed": f"mean_unclassified={mean_unclassified:.6g}",
                "metric": f"n={len(unclassified_values)}",
                "status": "MATCH" if (not math.isnan(mean_unclassified) and mean_unclassified >= args.min_unclassified_fraction) else "MISMATCH",
            }
        )
    else:
        claim_rows.append(
            {
                "claim_type": "unclassified_reads",
                "feature": "unclassified read fraction",
                "expected": "not evaluated from MetaPhlAn marker profiles",
                "observed": "not reported by MetaPhlAn profile output",
                "metric": "n=0",
                "status": "NOT_APPLICABLE",
            }
        )

    write_tsv(args.outdir / "claim_checks.tsv", claim_rows, ["claim_type", "feature", "expected", "observed", "metric", "status"])
    write_tsv(args.outdir / "sample_phylum_relative_abundance.tsv", sample_rows, ["sampleID", "group", "host_subject_id", *sorted(overall)])
    write_tsv(args.outdir / "group_mean_phylum_relative_abundance.tsv", group_mean_rows, ["phylum", "overall_mean", *groups])
    write_tsv(args.outdir / "top_phyla_by_group.tsv", top_rows, ["group", "rank", "phylum", "mean_relative_abundance"])
    write_tsv(args.outdir / "bray_curtis_distances.tsv", distance_rows, ["comparison", "sample_a", "sample_b", "distance"])
    write_tsv(args.outdir / "unclassified_fraction.tsv", unclassified_rows, ["sampleID", "group", source_column, "unclassified_fraction"])
    stacked_bar_svg(args.outdir / "group_mean_phylum_composition.svg", figure_means, figure_taxa)
    distance_svg(
        args.outdir / "bray_curtis_distance_summary.svg",
        {
            f"within {args.group_a}": mean(within_a),
            f"within {args.group_b}": mean(within_b),
            "between groups": between_mean,
        },
    )

    status_counts = defaultdict(int)
    for row in claim_rows:
        status_counts[str(row["status"])] += 1
    summary = {
        "project": args.project,
        "paper_title": args.paper_title,
        "doi": args.doi,
        "bioproject": args.bioproject,
        "pipeline": "nf-core/taxprofiler",
        "pipeline_version": args.pipeline_version,
        "database": args.database,
        "profile_format": args.profile_format,
        "result_dir": str(args.result_dir),
        "metadata": str(args.metadata),
        "samples_used": len(samples),
        "group_counts": {group: sum(1 for sample in samples if metadata[sample]["group"] == group) for group in groups},
        "profile_paths": {sample: str(path) for sample, path in sorted(profiles.items())},
        "kraken_reports": {sample: str(path) for sample, path in sorted(profiles.items())} if args.profile_format == "kraken2" else {},
        "metaphlan_profiles": {sample: str(path) for sample, path in sorted(profiles.items())} if args.profile_format == "metaphlan" else {},
        "skipped_candidate_profiles": skipped,
        "top_phyla": top_taxa,
        "dominant_phyla_expected_observed": expected_observed,
        "mean_unclassified_fraction": safe_float(mean_unclassified),
        "bray_curtis": {
            "within_group_a_mean": safe_float(mean(within_a)),
            "within_group_b_mean": safe_float(mean(within_b)),
            "within_combined_mean": safe_float(within_mean),
            "between_groups_mean": safe_float(between_mean),
            "between_minus_within": safe_float(overlap_delta),
            "overlap_delta_threshold": args.overlap_delta_threshold,
        },
        "claim_status_counts": dict(status_counts),
        "overall_status": "PASS_WITH_LIMITATIONS" if status_counts["MATCH"] >= 2 else "FAIL",
        "limitations": [
            "Uses Kraken2 PlusPF-16 instead of the paper's stated Kraken2 standard database built 2025-11-21.",
            "Uses phylum-level Kraken2 report counts, normalized after removing unclassified reads, to mirror the published Figure 1 framing.",
            "Does not reproduce strain-level, functional, internal-standard, PERMANOVA, or host-phenotype analyses.",
            "Repeated samples from the same participant are treated as samples for this bounded check, matching the visual sample-level figure target.",
        ]
        if args.profile_format == "kraken2"
        else [
            "Uses MetaPhlAn marker-based relative abundance rather than the paper's stated Kraken2 read-assignment database.",
            "Uses phylum-level MetaPhlAn profile abundances, renormalized across detected phyla for the same high-level Figure 1 framing.",
            "MetaPhlAn profiles do not report a Kraken2-style unclassified read fraction, so that paper limitation is not evaluated in this add-on.",
            "Does not reproduce strain-level, functional, internal-standard, PERMANOVA, or host-phenotype analyses.",
            "Repeated samples from the same participant are treated as samples for this bounded check, matching the visual sample-level figure target.",
        ],
    }
    (args.outdir / "comparison_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    with (args.outdir / "comparison_summary.md").open("w") as handle:
        handle.write(f"# {args.project} taxprofiler comparison\n\n")
        handle.write(f"Status: `{summary['overall_status']}`\n\n")
        handle.write(f"Paper: {args.paper_title}\n\n")
        handle.write(f"DOI: `{args.doi}`\n\n")
        handle.write(f"Samples used: `{len(samples)}`\n\n")
        handle.write(f"Group counts: `{summary['group_counts']}`\n\n")
        handle.write("## Claim Checks\n\n")
        handle.write("| Claim | Observed | Status |\n")
        handle.write("| --- | --- | --- |\n")
        for row in claim_rows:
            handle.write(f"| {row['feature']} | {row['observed']} | `{row['status']}` |\n")
        handle.write("\n## Main Limitations\n\n")
        for item in summary["limitations"]:
            handle.write(f"- {item}\n")
        handle.write("\n## Outputs\n\n")
        for path in planned:
            handle.write(f"- `{path}`\n")

    print(json.dumps({"status": summary["overall_status"], "samples_used": len(samples), "claim_status_counts": dict(status_counts)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

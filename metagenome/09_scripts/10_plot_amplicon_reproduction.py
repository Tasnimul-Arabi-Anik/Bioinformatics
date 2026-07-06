#!/usr/bin/env python3
"""Generate reusable figures from amplicon publication-reproduction reports."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create publication-reproduction figures from the TSV outputs produced by "
            "07_compare_real_manuscript_amplicon.py."
        )
    )
    parser.add_argument("--comparison-dir", required=True, type=Path, help="Directory containing claim_checks.tsv and related TSVs.")
    parser.add_argument("--outdir", type=Path, help="Figure output directory. Default: <comparison-dir>/figures.")
    parser.add_argument("--project-name", default="", help="Short title used in figure subtitles.")
    parser.add_argument("--groups", default="", help="Optional comma-separated group order.")
    parser.add_argument("--top-n", default=12, type=int, help="Number of taxa to show in each abundance heatmap.")
    parser.add_argument("--rank-heatmaps", default="Phylum,Family,Genus", help="Comma-separated ranks to plot when group_mean_rank_relative_abundance.tsv exists.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing figure files.")
    parser.add_argument("--formats", default="png,svg", help="Comma-separated output formats: png,svg,pdf.")
    return parser.parse_args()


def read_tsv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"Required file not found: {path}")
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def read_tsv_if_exists(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_figure(fig, stem: Path, formats: list[str], force: bool) -> list[str]:
    written = []
    for fmt in formats:
        out = stem.with_suffix(f".{fmt}")
        if out.exists() and not force:
            raise SystemExit(f"Refusing to overwrite existing figure without --force: {out}")
        fig.savefig(out, bbox_inches="tight", dpi=220)
        written.append(str(out))
    return written


def clean_float(value: str) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(parsed) or math.isinf(parsed):
        return 0.0
    return parsed


def ordered_groups(observed: list[str], requested: str) -> list[str]:
    seen = []
    for group in observed:
        if group not in seen:
            seen.append(group)
    if not requested:
        return seen
    requested_groups = [item.strip() for item in requested.split(",") if item.strip()]
    return [group for group in requested_groups if group in seen] + [group for group in seen if group not in requested_groups]


def make_alpha_figure(rows: list[dict[str, str]], outdir: Path, title: str, group_order: list[str], formats: list[str], force: bool) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    by_group: dict[str, list[float]] = {group: [] for group in group_order}
    for row in rows:
        group = row.get("group", "")
        if group in by_group:
            by_group[group].append(clean_float(row.get("shannon", "")))

    labels = [group for group in group_order if by_group.get(group)]
    data = [by_group[group] for group in labels]
    if not data:
        return []

    palette = ["#2F6F73", "#C7503A", "#E3A72F", "#6B5CA5", "#4F8F3A", "#8A5A44", "#3C78A8", "#B24C7A"]
    fig_width = max(7.0, 1.25 * len(labels))
    fig, ax = plt.subplots(figsize=(fig_width, 4.8))
    boxes = ax.boxplot(data, patch_artist=True, widths=0.55, showfliers=False)
    for index, box in enumerate(boxes["boxes"]):
        box.set_facecolor(palette[index % len(palette)])
        box.set_alpha(0.22)
        box.set_edgecolor(palette[index % len(palette)])
        box.set_linewidth(1.5)
    for element in ["whiskers", "caps", "medians"]:
        for artist in boxes[element]:
            artist.set_color("#303030")
            artist.set_linewidth(1.2)

    for group_index, values in enumerate(data, start=1):
        color = palette[(group_index - 1) % len(palette)]
        for value_index, value in enumerate(values):
            jitter = ((value_index % 7) - 3) * 0.035
            ax.scatter(group_index + jitter, value, s=35, color=color, edgecolor="white", linewidth=0.6, zorder=3)

    ax.set_xticks(range(1, len(labels) + 1), labels, rotation=30, ha="right")
    ax.set_ylabel("Shannon diversity")
    ax.set_title("Alpha Diversity", loc="left", fontsize=14, fontweight="bold")
    if title:
        ax.text(0.0, 1.02, title, transform=ax.transAxes, fontsize=10, color="#444444", va="bottom")
    ax.grid(axis="y", color="#DDDDDD", linewidth=0.8)
    ax.spines[["top", "right"]].set_visible(False)
    return write_figure(fig, outdir / "alpha_diversity_shannon", formats, force)


def make_genus_heatmap(rows: list[dict[str, str]], outdir: Path, title: str, group_order: list[str], top_n: int, formats: list[str], force: bool) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if not rows:
        return []
    groups = [group for group in group_order if group in rows[0] and group != "genus"]
    if not groups:
        groups = [column for column in rows[0] if column != "genus"]

    scored = []
    for row in rows:
        values = [clean_float(row.get(group, "")) for group in groups]
        scored.append((sum(values), row.get("genus", ""), values))
    selected = sorted(scored, key=lambda item: item[0], reverse=True)[:top_n]
    selected = [item for item in selected if item[0] > 0]
    if not selected:
        return []

    genera = [item[1] for item in selected]
    matrix = [[value * 100 for value in item[2]] for item in selected]

    fig_height = max(4.8, 0.36 * len(genera) + 1.7)
    fig_width = max(7.2, 1.05 * len(groups) + 4.0)
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    image = ax.imshow(matrix, aspect="auto", cmap="viridis")
    ax.set_xticks(range(len(groups)), groups, rotation=30, ha="right")
    ax.set_yticks(range(len(genera)), genera)
    ax.set_title("Top Genus-Level Relative Abundance", loc="left", fontsize=14, fontweight="bold")
    if title:
        ax.text(0.0, 1.02, title, transform=ax.transAxes, fontsize=10, color="#444444", va="bottom")
    cbar = fig.colorbar(image, ax=ax, fraction=0.035, pad=0.03)
    cbar.set_label("Mean relative abundance (%)")
    ax.spines[["top", "right", "left", "bottom"]].set_visible(False)
    ax.tick_params(axis="both", length=0)

    for y, row in enumerate(matrix):
        for x, value in enumerate(row):
            if value >= 1:
                ax.text(x, y, f"{value:.1f}", ha="center", va="center", fontsize=7, color="white" if value > 15 else "black")

    return write_figure(fig, outdir / "top_genera_heatmap", formats, force)


def make_rank_heatmap(
    rows: list[dict[str, str]],
    outdir: Path,
    title: str,
    group_order: list[str],
    rank: str,
    top_n: int,
    formats: list[str],
    force: bool,
) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rank_rows = [row for row in rows if row.get("rank", "").lower() == rank.lower()]
    if not rank_rows:
        return []
    groups = [group for group in group_order if group in rank_rows[0] and group not in {"rank", "taxon"}]
    if not groups:
        groups = [column for column in rank_rows[0] if column not in {"rank", "taxon"}]

    scored = []
    for row in rank_rows:
        values = [clean_float(row.get(group, "")) for group in groups]
        scored.append((sum(values), row.get("taxon", ""), values))
    selected = sorted(scored, key=lambda item: item[0], reverse=True)[:top_n]
    selected = [item for item in selected if item[0] > 0 and item[1]]
    if not selected:
        return []

    taxa = [item[1] for item in selected]
    matrix = [[value * 100 for value in item[2]] for item in selected]

    fig_height = max(4.8, 0.36 * len(taxa) + 1.7)
    fig_width = max(7.2, 1.05 * len(groups) + 4.0)
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    image = ax.imshow(matrix, aspect="auto", cmap="viridis")
    ax.set_xticks(range(len(groups)), groups, rotation=30, ha="right")
    ax.set_yticks(range(len(taxa)), taxa)
    ax.set_title(f"Top {rank}-Level Relative Abundance", loc="left", fontsize=14, fontweight="bold")
    if title:
        ax.text(0.0, 1.02, title, transform=ax.transAxes, fontsize=10, color="#444444", va="bottom")
    cbar = fig.colorbar(image, ax=ax, fraction=0.035, pad=0.03)
    cbar.set_label("Mean relative abundance (%)")
    ax.spines[["top", "right", "left", "bottom"]].set_visible(False)
    ax.tick_params(axis="both", length=0)

    for y, row_values in enumerate(matrix):
        for x, value in enumerate(row_values):
            if value >= 1:
                ax.text(x, y, f"{value:.1f}", ha="center", va="center", fontsize=7, color="white" if value > 15 else "black")

    return write_figure(fig, outdir / f"top_{rank.lower()}_heatmap", formats, force)


def make_claim_figure(rows: list[dict[str, str]], outdir: Path, title: str, formats: list[str], force: bool) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    statuses = Counter(row.get("status", "UNKNOWN") or "UNKNOWN" for row in rows)
    ordered = [status for status in ["MATCH", "MISMATCH", "PASS_WITH_LIMITATIONS", "FAIL", "BLOCKED", "UNKNOWN"] if statuses.get(status)]
    if not ordered:
        return []

    colors = {
        "MATCH": "#2F6F73",
        "MISMATCH": "#C7503A",
        "PASS_WITH_LIMITATIONS": "#E3A72F",
        "FAIL": "#8F2D2D",
        "BLOCKED": "#6B5CA5",
        "UNKNOWN": "#777777",
    }
    fig, ax = plt.subplots(figsize=(6.8, 3.8))
    values = [statuses[status] for status in ordered]
    ax.barh(ordered, values, color=[colors.get(status, "#777777") for status in ordered])
    for y, value in enumerate(values):
        ax.text(value + 0.05, y, str(value), va="center", fontsize=10)
    ax.set_xlabel("Claim checks")
    ax.set_title("Manuscript Claim Direction Checks", loc="left", fontsize=14, fontweight="bold")
    if title:
        ax.text(0.0, 1.03, title, transform=ax.transAxes, fontsize=10, color="#444444", va="bottom")
    ax.set_xlim(0, max(values) + 1)
    ax.grid(axis="x", color="#DDDDDD", linewidth=0.8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    return write_figure(fig, outdir / "claim_check_status", formats, force)


def main() -> int:
    args = parse_args()
    comparison_dir = args.comparison_dir.resolve()
    if not comparison_dir.exists():
        raise SystemExit(f"comparison directory not found: {comparison_dir}")
    try:
        comparison_dir.relative_to(ROOT)
    except ValueError as exc:
        raise SystemExit(f"comparison directory must stay inside workspace: {comparison_dir}") from exc

    outdir = (args.outdir or comparison_dir / "figures").resolve()
    try:
        outdir.relative_to(ROOT)
    except ValueError as exc:
        raise SystemExit(f"output directory must stay inside workspace: {outdir}") from exc
    outdir.mkdir(parents=True, exist_ok=True)

    formats = [item.strip().lower() for item in args.formats.split(",") if item.strip()]
    allowed = {"png", "svg", "pdf"}
    bad_formats = sorted(set(formats) - allowed)
    if bad_formats:
        raise SystemExit(f"Unsupported formats: {', '.join(bad_formats)}")

    alpha_rows = read_tsv(comparison_dir / "sample_alpha_diversity.tsv")
    abundance_rows = read_tsv(comparison_dir / "group_mean_genus_relative_abundance.tsv")
    rank_abundance_rows = read_tsv_if_exists(comparison_dir / "group_mean_rank_relative_abundance.tsv")
    claim_rows = read_tsv(comparison_dir / "claim_checks.tsv")
    group_order = ordered_groups([row.get("group", "") for row in alpha_rows if row.get("group")], args.groups)

    written: list[str] = []
    written.extend(make_alpha_figure(alpha_rows, outdir, args.project_name, group_order, formats, args.force))
    written.extend(make_genus_heatmap(abundance_rows, outdir, args.project_name, group_order, args.top_n, formats, args.force))
    rank_heatmaps = [item.strip() for item in args.rank_heatmaps.split(",") if item.strip()]
    for rank in rank_heatmaps:
        written.extend(make_rank_heatmap(rank_abundance_rows, outdir, args.project_name, group_order, rank, args.top_n, formats, args.force))
    written.extend(make_claim_figure(claim_rows, outdir, args.project_name, formats, args.force))

    manifest = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "comparison_dir": str(comparison_dir),
        "project_name": args.project_name,
        "groups": group_order,
        "top_n": args.top_n,
        "rank_heatmaps": [item.strip() for item in args.rank_heatmaps.split(",") if item.strip()],
        "formats": formats,
        "figures": written,
    }
    manifest_path = outdir / "figure_manifest.json"
    if manifest_path.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite existing manifest without --force: {manifest_path}")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"status": "PASS", "figures": written, "manifest": str(manifest_path)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

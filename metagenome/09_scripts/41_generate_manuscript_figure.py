#!/usr/bin/env python3
"""Generate manuscript-style figures from workspace TSV/JSON tables.

This is a bounded plotting helper, not a statistics package. It is intended for
common report figures that future agents can adapt with small option changes.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import colormaps
from matplotlib.patches import Patch


ROOT = Path(__file__).resolve().parents[1]
STYLE = ROOT / "templates" / "figures" / "manuscript_figure_style.mplstyle"

PALETTE = [
    "#2563eb",
    "#0f766e",
    "#c2410c",
    "#7c3aed",
    "#ca8a04",
    "#0891b2",
    "#be123c",
    "#4d7c0f",
    "#9333ea",
    "#64748b",
    "#14b8a6",
    "#f59e0b",
    "#dc2626",
]

STATUS_COLORS = {
    "PASS": "#0f766e",
    "PASS_WITH_LIMITATIONS": "#0f766e",
    "MATCH": "#0f766e",
    "PRESENT": "#0f766e",
    "FAIL": "#dc2626",
    "MISMATCH": "#dc2626",
    "ABSENT": "#dc2626",
    "BLOCKED": "#dc2626",
    "WARN": "#f59e0b",
    "WARNING": "#f59e0b",
    "PARTIAL": "#f59e0b",
    "NEEDS_TRIAGE": "#f59e0b",
    "UNKNOWN": "#64748b",
}


def read_tsv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"Input file does not exist: {path}")
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def read_matrix(path: Path) -> tuple[list[str], list[str], np.ndarray]:
    if not path.exists():
        raise SystemExit(f"Input file does not exist: {path}")
    with path.open(newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        header = next(reader, None)
        if not header or len(header) < 2:
            raise SystemExit(f"Matrix input needs one feature column and at least one value column: {path}")
        columns = header[1:]
        labels: list[str] = []
        values: list[list[float]] = []
        for line_no, row in enumerate(reader, start=2):
            if len(row) != len(header):
                raise SystemExit(f"Line {line_no} in {path} has {len(row)} fields, expected {len(header)}")
            labels.append(row[0])
            try:
                values.append([float(item) for item in row[1:]])
            except ValueError as exc:
                raise SystemExit(f"Line {line_no} in {path} has a non-numeric value: {exc}") from exc
    return labels, columns, np.array(values, dtype=float)


def safe_float(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(out) or math.isinf(out):
        return None
    return out


def short_label(value: str, max_chars: int = 46) -> str:
    value = re.sub(r"\s+", " ", value or "").strip()
    if len(value) <= max_chars:
        return value
    return value[: max_chars - 1].rstrip() + "..."


def pretty_label(value: str, max_chars: int = 46) -> str:
    return short_label((value or "").replace("_", " "), max_chars)


def resolve_cmap(name: str):
    if name in colormaps:
        return name
    try:
        import seaborn as sns
    except ImportError as exc:
        raise SystemExit(f"Unknown Matplotlib colormap and seaborn is unavailable: {name}") from exc
    try:
        return sns.color_palette(name, as_cmap=True)
    except ValueError as exc:
        raise SystemExit(f"Unknown Matplotlib/seaborn colormap: {name}") from exc


def apply_style() -> None:
    if STYLE.exists():
        plt.style.use(str(STYLE))


def save_figure(fig: plt.Figure, output_prefix: Path, formats: list[str], manifest: dict[str, str]) -> None:
    output_prefix.parent.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for fmt in formats:
        out = output_prefix.with_suffix(f".{fmt}")
        fig.savefig(out)
        written.append(str(out))
    plt.close(fig)

    manifest_path = Path(f"{output_prefix}.manifest.tsv")
    with manifest_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=["key", "value"])
        writer.writeheader()
        for key, value in manifest.items():
            writer.writerow({"key": key, "value": value})
        writer.writerow({"key": "files", "value": ";".join(written)})


def add_common(parser: argparse.ArgumentParser, default_stem: str) -> None:
    parser.add_argument(
        "--output-prefix",
        type=Path,
        default=ROOT / "08_reports" / "manuscript_synthesis" / default_stem,
        help="Output prefix. PNG/SVG suffixes and a .manifest.tsv file are added automatically.",
    )
    parser.add_argument("--title", default=None, help="Figure title.")
    parser.add_argument("--formats", nargs="+", default=["png", "svg"], choices=["png", "svg", "pdf"])


def route_evidence(args: argparse.Namespace) -> None:
    rows = read_tsv(args.input)
    categories = [
        ("Wrapper", "wrapper_ready"),
        ("Workflow\ncached", "workflow_cached"),
        ("Technical\nPASS", "best_validation_status"),
        ("Biological\nreports", "biological_report_count"),
        ("Database\nnote", "database_note"),
    ]
    values: list[list[float]] = []
    labels: list[str] = []
    count_labels: list[int] = []
    for row in rows:
        labels.append(f"{row.get('route', '')}\n{row.get('pinned_version', '')}")
        count = int(row.get("biological_report_count") or 0)
        count_labels.append(count)
        current = []
        for _, field in categories:
            if field == "best_validation_status":
                current.append(1.0 if row.get(field) == "PASS" else 0.0)
            elif field == "biological_report_count":
                current.append(min(count, args.report_cap) / args.report_cap)
            elif field == "database_note":
                current.append(1.0 if row.get(field) else 0.0)
            else:
                current.append(1.0 if row.get(field) == "True" else 0.0)
        values.append(current)

    fig, ax = plt.subplots(figsize=(8.8, 4.9))
    im = ax.imshow(values, cmap="viridis", vmin=0, vmax=1, aspect="auto")
    ax.set_title(args.title or "Route evidence map", loc="left", pad=14)
    ax.set_xticks(range(len(categories)), [item[0] for item in categories])
    ax.set_yticks(range(len(labels)), labels)
    ax.tick_params(length=0)
    for y, row in enumerate(values):
        for x, value in enumerate(row):
            if x == 3:
                text = str(count_labels[y])
            else:
                text = "yes" if value >= 0.99 else "no"
            ax.text(x, y, text, ha="center", va="center", fontsize=8, color="white" if value > 0.55 else "#0f172a")
    cbar = fig.colorbar(im, ax=ax, fraction=0.034, pad=0.02)
    cbar.set_label("Evidence present")
    fig.text(
        0.01,
        0.01,
        f"Biological reports capped at {args.report_cap} for color scaling; route interpretation still requires limitations.",
        fontsize=8,
        color="#475569",
    )
    fig.tight_layout()
    save_figure(
        fig,
        args.output_prefix,
        args.formats,
        {
            "kind": "route-evidence",
            "source": str(args.input),
            "message": "Workspace route readiness summary; this is not a biological pass by itself.",
        },
    )


def status_summary(args: argparse.Namespace) -> None:
    if not args.summary_json.exists():
        raise SystemExit(f"Summary JSON does not exist: {args.summary_json}")
    summary = json.loads(args.summary_json.read_text())["summary"]
    registry = read_tsv(args.registry)
    status_counts = Counter(row.get("status", "UNKNOWN") for row in registry)

    database_counts = {
        "Verified\nstorage": int(summary.get("verified_storage_database_count", 0)),
        "Deferred\nDB gates": int(summary.get("deferred_database_count", 0)),
        "Unregistered\nstorage": int(summary.get("unregistered_storage_asset_count", 0)),
    }
    readiness_counts = {
        "Source\naudits": int(summary.get("source_audit_count", 0)),
        "Routes": int(summary.get("route_count", 0)),
        "Errors": int(summary.get("error_count", 0)),
        "Warnings": int(summary.get("warning_count", 0)),
    }
    registry_order = ["PASS_WITH_LIMITATIONS", "PASS", "BLOCKED", "NEEDS_TRIAGE", "FAIL"]
    registry_counts = {status: status_counts.get(status, 0) for status in registry_order if status_counts.get(status, 0)}

    fig, axes = plt.subplots(1, 3, figsize=(12.4, 4.0), gridspec_kw={"width_ratios": [1.1, 1.2, 1]})
    fig.suptitle(args.title or "Workspace readiness and evidence status", x=0.01, y=1.03, ha="left", fontsize=12, weight="bold")

    panels = [
        (axes[0], database_counts, "Database posture"),
        (axes[1], registry_counts, "Publication records"),
        (axes[2], readiness_counts, "Readiness roll-up"),
    ]
    for ax, data, title in panels:
        names = list(data)
        values = list(data.values())
        colors = [STATUS_COLORS.get(name.replace("\n", "_"), PALETTE[i % len(PALETTE)]) for i, name in enumerate(names)]
        ax.bar(names, values, color=colors)
        ax.set_title(title, loc="left", fontsize=10)
        ax.set_ylabel("Records")
        for i, value in enumerate(values):
            ax.text(i, value + max(values + [1]) * 0.03, str(value), ha="center", fontsize=8)
    fig.tight_layout()
    save_figure(
        fig,
        args.output_prefix,
        args.formats,
        {
            "kind": "status-summary",
            "source": f"{args.summary_json};{args.registry}",
            "message": "Workspace database, publication-record, and readiness count summary.",
        },
    )


def claim_dotplot(args: argparse.Namespace) -> None:
    rows = read_tsv(args.input)
    if not rows:
        raise SystemExit(f"No rows found in claim-check table: {args.input}")
    labels = [
        f"{pretty_label(row.get('feature', 'feature'), args.max_label_chars)}\n{pretty_label(row.get('claim_type', ''), 34)}"
        for row in rows
    ]
    statuses = [row.get("status", "UNKNOWN") or "UNKNOWN" for row in rows]
    deltas = [safe_float(row.get(args.delta_column)) for row in rows]
    has_deltas = sum(value is not None for value in deltas) >= 2
    y = np.arange(len(rows))[::-1]
    height = max(3.1, min(10.5, 1.2 + 0.42 * len(rows)))
    fig, ax = plt.subplots(figsize=(8.2, height))

    colors = [STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"]) for status in statuses]
    if has_deltas:
        x = np.array([value if value is not None else 0.0 for value in deltas], dtype=float)
        ax.axvline(0, color="#475569", linewidth=0.8)
        ax.hlines(y, 0, x, color="#cbd5e1", linewidth=1.3, zorder=1)
        ax.scatter(x, y, s=55, color=colors, edgecolor="white", linewidth=0.7, zorder=2)
        ax.set_xlabel(args.x_label or args.delta_column.replace("_", " "))
    else:
        order = ["MATCH", "PRESENT", "PARTIAL", "MISMATCH", "ABSENT", "FAIL", "UNKNOWN"]
        seen = [item for item in order if item in statuses] + sorted(set(statuses) - set(order))
        x_positions = {status: i for i, status in enumerate(seen)}
        x = np.array([x_positions[status] for status in statuses], dtype=float)
        ax.scatter(x, y, s=62, color=colors, edgecolor="white", linewidth=0.7)
        ax.set_xticks(range(len(seen)), [short_label(item, 18) for item in seen], rotation=20, ha="right")
        ax.set_xlabel("Claim status")

    ax.set_yticks(y, labels)
    ax.set_title(args.title or "Claim-check summary", loc="left", pad=12)
    ax.grid(axis="x", alpha=0.6)
    handles = []
    for status in sorted(set(statuses)):
        handles.append(Patch(facecolor=STATUS_COLORS.get(status, STATUS_COLORS["UNKNOWN"]), label=status))
    ax.legend(handles=handles, loc="lower right")
    fig.tight_layout()
    save_figure(
        fig,
        args.output_prefix,
        args.formats,
        {
            "kind": "claim-dotplot",
            "source": str(args.input),
            "message": "Claim-check visualization; text interpretation must come from the source comparison report.",
        },
    )


def stacked_abundance(args: argparse.Namespace) -> None:
    rows = read_tsv(args.input)
    if args.filter_column:
        if args.filter_value is None:
            raise SystemExit("--filter-value is required when --filter-column is used")
        if args.filter_column not in rows[0]:
            raise SystemExit(f"Filter column is absent from stacked abundance input: {args.filter_column}")
        rows = [row for row in rows if row.get(args.filter_column) == args.filter_value]
        if not rows:
            raise SystemExit(f"No rows matched {args.filter_column}={args.filter_value} in {args.input}")
    required = [args.sample_column, args.taxon_column, args.value_column]
    if args.group_column:
        required.append(args.group_column)
    missing = [name for name in required if name not in rows[0]]
    if missing:
        raise SystemExit(f"Stacked abundance input is missing columns: {', '.join(missing)}")

    sample_group: dict[str, str] = {}
    sample_taxon: dict[str, defaultdict[str, float]] = defaultdict(lambda: defaultdict(float))
    taxon_total: Counter[str] = Counter()
    for line_no, row in enumerate(rows, start=2):
        sample = row[args.sample_column]
        taxon = row[args.taxon_column]
        value = safe_float(row.get(args.value_column))
        if value is None:
            raise SystemExit(f"Line {line_no} has non-numeric {args.value_column}: {row.get(args.value_column)}")
        sample_taxon[sample][taxon] += value
        taxon_total[taxon] += value
        if args.group_column:
            sample_group[sample] = row[args.group_column]

    samples = list(sample_taxon)
    if args.group_column:
        samples.sort(key=lambda item: (sample_group.get(item, ""), item))
    else:
        samples.sort()
    top_taxa = [taxon for taxon, _ in taxon_total.most_common(args.top_n) if taxon.lower() != "other"]
    if "Other" in taxon_total and "Other" not in top_taxa:
        top_taxa.append("Other")

    collapsed: dict[str, dict[str, float]] = {}
    for sample in samples:
        current = {taxon: sample_taxon[sample].get(taxon, 0.0) for taxon in top_taxa}
        other_value = sum(value for taxon, value in sample_taxon[sample].items() if taxon not in top_taxa)
        if other_value:
            current["Other"] = current.get("Other", 0.0) + other_value
        collapsed[sample] = current
    taxa = [taxon for taxon in top_taxa if any(collapsed[sample].get(taxon, 0.0) for sample in samples)]
    if any(collapsed[sample].get("Other", 0.0) for sample in samples) and "Other" not in taxa:
        taxa.append("Other")

    width = max(6.8, min(16.0, 3.0 + 0.28 * len(samples)))
    fig, ax = plt.subplots(figsize=(width, 4.8))
    bottom = np.zeros(len(samples))
    x = np.arange(len(samples))
    scale = 100.0 if args.percent else 1.0
    for i, taxon in enumerate(taxa):
        values = np.array([collapsed[sample].get(taxon, 0.0) * scale for sample in samples])
        color = "#cbd5e1" if taxon.lower() == "other" else PALETTE[i % len(PALETTE)]
        ax.bar(x, values, bottom=bottom, color=color, width=0.82, label=taxon, linewidth=0)
        bottom += values

    if args.group_column:
        group_changes = [i for i in range(1, len(samples)) if sample_group.get(samples[i]) != sample_group.get(samples[i - 1])]
        for idx in group_changes:
            ax.axvline(idx - 0.5, color="#94a3b8", linewidth=0.8)
        group_centers = []
        start = 0
        for idx in group_changes + [len(samples)]:
            group_centers.append((start, idx - 1, sample_group.get(samples[start], "")))
            start = idx
        for start, end, group in group_centers:
            ax.text((start + end) / 2, -0.12, short_label(group, 18), transform=ax.get_xaxis_transform(), ha="center", va="top", fontsize=8)

    ax.set_xticks(x, [short_label(sample, args.max_label_chars) for sample in samples], rotation=90)
    ax.set_ylabel("Relative abundance (%)" if args.percent else args.value_column.replace("_", " "))
    ax.set_title(args.title or "Taxonomic composition", loc="left", pad=12)
    ax.set_xlim(-0.6, len(samples) - 0.4)
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), title=args.taxon_column)
    fig.tight_layout()
    save_figure(
        fig,
        args.output_prefix,
        args.formats,
        {
            "kind": "stacked-abundance",
            "source": str(args.input),
            "message": "Stacked composition plot from long-format abundance table.",
        },
    )


def heatmap(args: argparse.Namespace) -> None:
    labels, columns, values = read_matrix(args.input)
    if args.top_n and args.top_n > 0 and len(labels) > args.top_n:
        scores = np.nanmax(np.abs(values), axis=1)
        keep = np.argsort(scores)[::-1][: args.top_n]
        labels = [labels[idx] for idx in keep]
        values = values[keep, :]
    plot_values = values.copy()
    colorbar_label = args.colorbar_label
    if args.scale == "row-z":
        means = plot_values.mean(axis=1, keepdims=True)
        stds = plot_values.std(axis=1, keepdims=True)
        stds[stds == 0] = 1
        plot_values = (plot_values - means) / stds
        colorbar_label = colorbar_label or "Row z-score"

    fig_width = max(5.8, min(16.0, 2.0 + 0.32 * len(columns)))
    fig_height = max(4.0, min(12.0, 1.8 + 0.28 * len(labels)))
    fig, ax = plt.subplots(figsize=(fig_width, fig_height))
    im = ax.imshow(plot_values, cmap=resolve_cmap(args.cmap), aspect="auto")
    ax.set_title(args.title or "Feature heatmap", loc="left", pad=12)
    ax.set_xticks(range(len(columns)), [short_label(item, args.max_label_chars) for item in columns], rotation=90)
    ax.set_yticks(range(len(labels)), [short_label(item, args.max_label_chars) for item in labels])
    ax.tick_params(length=0)
    if args.annotate and plot_values.size <= 120:
        for row_idx in range(plot_values.shape[0]):
            for col_idx in range(plot_values.shape[1]):
                ax.text(col_idx, row_idx, f"{plot_values[row_idx, col_idx]:.2g}", ha="center", va="center", fontsize=7)
    cbar = fig.colorbar(im, ax=ax, fraction=0.032, pad=0.02)
    cbar.set_label(colorbar_label or "Value")
    fig.tight_layout()
    save_figure(
        fig,
        args.output_prefix,
        args.formats,
        {
            "kind": "heatmap",
            "source": str(args.input),
            "message": "Matrix heatmap; scaling choice recorded in command and manifest.",
        },
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate bounded manuscript-style figures from metagenome workspace outputs."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p = subparsers.add_parser("route-evidence", help="Plot route readiness/evidence heatmap.")
    p.add_argument(
        "--input",
        type=Path,
        default=ROOT / "08_reports" / "workspace_consolidation" / "pipeline_tool_readiness_routes.tsv",
    )
    p.add_argument("--report-cap", type=int, default=4, help="Cap biological report counts for color scaling.")
    add_common(p, "route_evidence_manuscript")
    p.set_defaults(func=route_evidence)

    p = subparsers.add_parser("status-summary", help="Plot database, registry, and readiness bar summaries.")
    p.add_argument(
        "--summary-json",
        type=Path,
        default=ROOT / "08_reports" / "workspace_consolidation" / "comprehensive_workspace_readiness.json",
    )
    p.add_argument(
        "--registry",
        type=Path,
        default=ROOT / "01_metadata" / "_publication_reproduction" / "publication_reproduction_registry.tsv",
    )
    add_common(p, "status_summary_manuscript")
    p.set_defaults(func=status_summary)

    p = subparsers.add_parser("claim-dotplot", help="Plot a claim_checks.tsv file.")
    p.add_argument("--input", type=Path, required=True, help="Claim-check TSV with feature, claim_type, status columns.")
    p.add_argument("--delta-column", default="delta_group_b_minus_group_a", help="Optional numeric column for lollipop x-axis.")
    p.add_argument("--x-label", default=None, help="Override x-axis label for numeric delta plots.")
    p.add_argument("--max-label-chars", type=int, default=46)
    add_common(p, "claim_dotplot_manuscript")
    p.set_defaults(func=claim_dotplot)

    p = subparsers.add_parser("stacked-abundance", help="Plot long-format relative abundance table.")
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--sample-column", default="sample")
    p.add_argument("--group-column", default="group")
    p.add_argument("--taxon-column", default="taxon")
    p.add_argument("--value-column", default="relative_abundance")
    p.add_argument("--filter-column", default=None, help="Optional column used to keep only matching rows.")
    p.add_argument("--filter-value", default=None, help="Value required in --filter-column.")
    p.add_argument("--top-n", type=int, default=12)
    p.add_argument("--max-label-chars", type=int, default=30)
    p.add_argument("--percent", action="store_true", help="Multiply values by 100 and label as percent.")
    add_common(p, "stacked_abundance_manuscript")
    p.set_defaults(func=stacked_abundance)

    p = subparsers.add_parser("heatmap", help="Plot a generic feature-by-sample matrix TSV.")
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--scale", choices=["none", "row-z"], default="none")
    p.add_argument("--top-n", type=int, default=0, help="Keep the top N rows by maximum absolute value before scaling.")
    p.add_argument("--cmap", default="viridis")
    p.add_argument("--colorbar-label", default=None)
    p.add_argument("--annotate", action="store_true")
    p.add_argument("--max-label-chars", type=int, default=30)
    add_common(p, "heatmap_manuscript")
    p.set_defaults(func=heatmap)

    return parser


def main() -> None:
    apply_style()
    args = build_parser().parse_args()
    args.output_prefix = args.output_prefix.resolve()
    args.func(args)


if __name__ == "__main__":
    main()

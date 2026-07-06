#!/usr/bin/env python3
"""Generate manuscript-style pangenome accumulation and circular tree figures.

Inputs are intentionally plain files from Panaroo/Roary/IQ-TREE plus optional
FetchM/FetchM2 metadata. The script avoids project-specific hard-coding so it
can be reused for future same-species cohorts.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.lines as mlines
import matplotlib.pyplot as plt
import numpy as np
from Bio import Phylo
from matplotlib.patches import Patch, Wedge
from PIL import Image


MISSING = {"", "absent", "missing", "na", "n/a", "none", "not reported", "unknown", "unavailable"}
SUPPORT_SH_ALRT_MIN = 80.0
SUPPORT_UFBOOT_MIN = 95.0

GPA_METADATA_COLUMNS = {
    "gene",
    "non-unique gene name",
    "annotation",
    "no. isolates",
    "no. sequences",
    "avg sequences per isolate",
    "genome fragment",
    "order within fragment",
    "accessory fragment",
    "accessory order with fragment",
    "qc",
    "min group size nuc",
    "max group size nuc",
    "avg group size nuc",
}

CURVE_STYLES = {
    "Conserved genes": {"key": "core", "color": "#e41a1c", "marker": "o"},
    "New genes": {"key": "new", "color": "#377eb8", "marker": "o"},
    "Pan-genome": {"key": "pan", "color": "#4daf4a", "marker": "o"},
    "Unique genes": {"key": "unique", "color": "#984ea3", "marker": "o"},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, required=True)
    parser.add_argument("--panaroo-gpa", type=Path, help="Panaroo gene_presence_absence.csv")
    parser.add_argument("--roary-gpa", type=Path, help="Roary gene_presence_absence.csv")
    parser.add_argument("--metadata", type=Path, help="FetchM/FetchM2 metadata CSV/TSV for strain/country/source labels.")
    parser.add_argument("--core-tree", type=Path, help="IQ-TREE treefile from core alignment.")
    parser.add_argument("--snp-tree", type=Path, help="IQ-TREE treefile from strict core SNP alignment.")
    parser.add_argument("--reps", type=int, default=1000, help="Genome-order permutations for pangenome curves.")
    parser.add_argument("--seed", type=int, default=20260704)
    parser.add_argument("--dpi", type=int, default=600)
    return parser.parse_args()


def clean(value: object | None) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.lower() in MISSING else text


def accession_key(value: str | None) -> str:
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


def sniff_dict_reader(path: Path) -> tuple[csv.DictReader, object]:
    handle = path.open(newline="")
    sample = handle.read(4096)
    handle.seek(0)
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t")
    except csv.Error:
        dialect = csv.excel_tab if "\t" in sample else csv.excel
    return csv.DictReader(handle, dialect=dialect), handle


def country_from_location(value: str) -> str:
    value = clean(value)
    if not value:
        return "Not reported"
    country = value.split(":", 1)[0].strip()
    return country if country.lower() not in MISSING else "Not reported"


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


def short_label(name: str) -> str:
    key_match = re.search(r"GC[AF]_\d+\.\d+_([^ ]+)", name)
    if key_match:
        label = key_match.group(1)
        label = re.sub(r"_genomic$", "", label)
        label = re.sub(r"^ASM\d+v\d+_", "", label)
        return label or name
    return re.sub(r"_genomic$", "", name)


def read_metadata(path: Path | None) -> dict[str, dict[str, str]]:
    if not path or not path.is_file():
        return {}
    metadata: dict[str, dict[str, str]] = {}
    reader, handle = sniff_dict_reader(path)
    with handle:
        for row in reader:
            accession = first(row, ["Assembly Accession", "assembly_accession", "accession", "Sequences", "tree_label"])
            tree_label = first(row, ["tree_label", "sample", "sample_id", "Assembly Name", "assembly_name"])
            key = accession_key(accession) or accession_key(tree_label)
            if not key and not tree_label:
                continue
            strain = first(
                row,
                [
                    "Organism Infraspecific Names Strain",
                    "strain_or_isolate",
                    "strain",
                    "isolate",
                    "Assembly Name",
                    "assembly_name",
                ],
            )
            country = first(row, ["country"])
            if not country:
                country = country_from_location(first(row, ["Geographic Location", "geo_loc_name", "location"]))
            source = first(row, ["Host", "host", "Isolation Source", "isolation_source", "source"])
            value = {
                "strain": strain or tree_label or accession or key,
                "country": country or "Not reported",
                "source": normalize_source(source),
            }
            if key:
                metadata[key] = value
            if tree_label:
                metadata[tree_label] = value
            if accession:
                metadata[accession] = value
    return metadata


def metadata_for_tip(name: str, metadata: dict[str, dict[str, str]]) -> tuple[str, str, str]:
    key = accession_key(name)
    values = metadata.get(key) or metadata.get(name) or {}
    strain = clean(values.get("strain")) or short_label(name)
    country = clean(values.get("country")) or "Not reported"
    source = clean(values.get("source")) or "NA"
    return strain, country, source


def read_gpa(path: Path) -> tuple[list[str], np.ndarray]:
    if not path.is_file():
        raise SystemExit(f"Missing gene presence/absence CSV: {path}")
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise SystemExit(f"CSV has no header: {path}")
        sample_columns = [
            field
            for field in reader.fieldnames
            if field and field.strip().lower() not in GPA_METADATA_COLUMNS
        ]
        if len(sample_columns) < 2:
            raise SystemExit(f"Could not detect genome columns in {path}")
        rows: list[list[bool]] = []
        for row in reader:
            rows.append([bool(clean(row.get(sample))) for sample in sample_columns])
    if not rows:
        raise SystemExit(f"No gene rows found in {path}")
    return sample_columns, np.array(rows, dtype=bool)


def accumulation_stats(matrix: np.ndarray, reps: int, seed: int) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    n_genes, n_genomes = matrix.shape
    pan = np.zeros((reps, n_genomes), dtype=float)
    core = np.zeros((reps, n_genomes), dtype=float)
    new = np.zeros((reps, n_genomes), dtype=float)
    unique = np.zeros((reps, n_genomes), dtype=float)
    for rep in range(reps):
        order = rng.permutation(n_genomes)
        seen = np.zeros(n_genes, dtype=bool)
        counts = np.zeros(n_genes, dtype=np.int16)
        for idx, genome_idx in enumerate(order):
            current = matrix[:, genome_idx]
            new[rep, idx] = np.sum(current & ~seen)
            seen |= current
            counts += current
            pan[rep, idx] = np.sum(seen)
            core[rep, idx] = np.sum(counts == idx + 1)
            unique[rep, idx] = np.sum(counts == 1)

    def summarize(values: np.ndarray, prefix: str, out: dict[str, np.ndarray]) -> None:
        out[f"{prefix}_mean"] = values.mean(axis=0)
        out[f"{prefix}_low"] = np.percentile(values, 2.5, axis=0)
        out[f"{prefix}_high"] = np.percentile(values, 97.5, axis=0)

    out: dict[str, np.ndarray] = {"x": np.arange(1, n_genomes + 1)}
    summarize(pan, "pan", out)
    summarize(core, "core", out)
    summarize(new, "new", out)
    summarize(unique, "unique", out)
    return out


def fit_power_law(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    valid = (x > 0) & (y > 0)
    log_x = np.log(x[valid])
    log_y = np.log(y[valid])
    gamma, log_kappa = np.polyfit(log_x, log_y, 1)
    return float(gamma), float(np.exp(log_kappa))


def save_figure(fig, output: Path, dpi: int) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp_png = output.with_suffix(".tmp.png")
    fig.savefig(tmp_png, dpi=dpi, facecolor="white")
    with Image.open(tmp_png) as image:
        image.convert("RGB").save(output.with_suffix(".tiff"), compression="tiff_lzw", dpi=(dpi, dpi))
        image.convert("RGB").save(output.with_suffix(".png"))
    tmp_png.unlink()
    fig.savefig(output.with_suffix(".pdf"), dpi=dpi, facecolor="white")


def draw_pangenome_panel(
    ax,
    stats: dict[str, np.ndarray],
    label: str,
    panel_label: str,
    y_max: float,
    show_ylabel: bool,
) -> None:
    x = stats["x"]
    gamma, kappa = fit_power_law(x, stats["pan_mean"])
    for curve_label, style in CURVE_STYLES.items():
        key = style["key"]
        mean = stats[f"{key}_mean"]
        low = stats[f"{key}_low"]
        high = stats[f"{key}_high"]
        yerr = np.vstack([mean - low, high - mean])
        ax.errorbar(
            x,
            mean,
            yerr=yerr,
            fmt=style["marker"] + "-",
            lw=3.1,
            elinewidth=1.8,
            markersize=5.8,
            capsize=0,
            color=style["color"],
            markerfacecolor=style["color"],
            markeredgecolor=style["color"],
            label=curve_label,
        )
    ax.plot(x, kappa * np.power(x, gamma), color="#e41a1c", lw=2.5, ls=(0, (6, 5)), alpha=0.9)
    ax.set_xlim(0.4, max(x) + 0.6)
    ax.set_ylim(0, y_max)
    ax.set_xlabel("Number of genomes", fontsize=15)
    if show_ylabel:
        ax.set_ylabel("Number of genes", fontsize=15)
    ax.tick_params(axis="both", labelsize=12.5, width=1.3, length=5)
    ax.grid(color="#e0e0e0", linewidth=1.0)
    for spine in ax.spines.values():
        spine.set_linewidth(1.4)
    ax.set_title(label, fontsize=16.5, pad=10)
    ax.text(-0.09, 1.04, panel_label, transform=ax.transAxes, ha="left", va="bottom", fontsize=17, fontweight="bold")
    ax.text(0.58, 0.47, f"$\\kappa$ = {kappa:.2f}\n$\\gamma$ = {gamma:.2f}", transform=ax.transAxes, ha="left", va="center", fontsize=18, fontweight="bold")


def write_pangenome_figure(outdir: Path, datasets: list[tuple[str, Path]], reps: int, seed: int, dpi: int) -> Path | None:
    if not datasets:
        return None
    built = []
    for idx, (label, path) in enumerate(datasets):
        samples, matrix = read_gpa(path)
        built.append((label, samples, accumulation_stats(matrix, reps, seed + idx * 101)))
    y_max = math.ceil(max(float(max(item[2]["pan_high"])) for item in built) * 1.08 / 1000) * 1000
    fig, axes = plt.subplots(1, len(built), figsize=(7.6 * len(built), 6.8), dpi=dpi, sharey=True)
    if len(built) == 1:
        axes = [axes]
    fig.subplots_adjust(left=0.075, right=0.985, top=0.88, bottom=0.22, wspace=0.08)
    for idx, (ax, (label, _samples, stats)) in enumerate(zip(axes, built)):
        draw_pangenome_panel(ax, stats, f"{label} pangenome accumulation", chr(ord("A") + idx), y_max, idx == 0)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=12.5, loc="lower center", bbox_to_anchor=(0.5, 0.045), ncol=4, handlelength=1.8, columnspacing=1.25)
    output = outdir / "Figure_pangenome_accumulation"
    save_figure(fig, output, dpi)
    plt.close(fig)
    return output.with_suffix(".tiff")


def polar_xy(radius: float, theta: float) -> tuple[float, float]:
    return radius * math.cos(theta), radius * math.sin(theta)


def normalized_degrees(theta: float) -> float:
    return (math.degrees(theta) + 180.0) % 360.0 - 180.0


def circular_layout(tree, start_angle: float = math.radians(104), gap: float = math.radians(28)):
    terminals = tree.get_terminals()
    n_tips = len(terminals)
    angle_span = 2 * math.pi - gap
    angles: dict[object, float] = {}
    ranges: dict[object, tuple[float, float]] = {}
    for i, tip in enumerate(terminals):
        theta = start_angle - angle_span * i / n_tips
        angles[tip] = theta
        ranges[tip] = (float(i), float(i))

    def assign(clade):
        if clade in angles:
            return angles[clade]
        child_ranges = []
        for child in clade.clades:
            assign(child)
            child_ranges.append(ranges[child])
        low = min(item[0] for item in child_ranges)
        high = max(item[1] for item in child_ranges)
        ranges[clade] = (low, high)
        angles[clade] = start_angle - angle_span * ((low + high) / 2) / n_tips
        return angles[clade]

    assign(tree.root)
    depths = tree.depths(unit_branch_lengths=False)
    if not max(depths.values()):
        depths = tree.depths(unit_branch_lengths=True)
    max_depth = max(depths.values()) or 1.0
    radii = {clade: 0.07 + 0.56 * depth / max_depth for clade, depth in depths.items()}
    return angles, radii, terminals, angle_span / n_tips


def draw_arc(ax, radius: float, theta1: float, theta2: float, **kwargs) -> None:
    steps = max(14, int(abs(theta2 - theta1) / (2 * math.pi) * 260))
    theta = np.linspace(theta1, theta2, steps)
    ax.plot(radius * np.cos(theta), radius * np.sin(theta), **kwargs)


def draw_radial(ax, r1: float, r2: float, theta: float, **kwargs) -> None:
    x1, y1 = polar_xy(r1, theta)
    x2, y2 = polar_xy(r2, theta)
    ax.plot([x1, x2], [y1, y2], **kwargs)


def support_count(clade) -> int:
    if not clade.clades:
        return 1
    return sum(support_count(child) for child in clade.clades)


def format_support_value(value: float) -> str:
    if abs(value - round(value)) < 0.05:
        return str(int(round(value)))
    return f"{value:.1f}".rstrip("0").rstrip(".")


def high_confidence_support_label(clade) -> str | None:
    raw = clean(getattr(clade, "name", None))
    if raw and "/" in raw:
        left, right = raw.split("/", 1)
        try:
            sh_alrt = float(left)
            ufboot = float(right)
        except ValueError:
            return None
        if sh_alrt >= SUPPORT_SH_ALRT_MIN and ufboot >= SUPPORT_UFBOOT_MIN:
            return format_support_value(ufboot)
        return None
    confidence = getattr(clade, "confidence", None)
    if confidence is not None and confidence >= SUPPORT_UFBOOT_MIN:
        return format_support_value(float(confidence))
    return None


def place_support_label(ax, label: str, theta: float, radius: float, placed: list[tuple[float, float]]) -> None:
    min_dist = 0.105
    for offset in (0.04, 0.08, -0.04, 0.12, -0.08, 0.16, -0.12, 0.2):
        x, y = polar_xy(max(0.03, radius + offset), theta)
        if all((x - px) ** 2 + (y - py) ** 2 > min_dist**2 for px, py in placed):
            placed.append((x, y))
            ax.text(x, y, label, ha="center", va="center", fontsize=7.2, color="black", bbox={"boxstyle": "round,pad=0.08", "fc": "white", "ec": "none", "alpha": 0.82}, zorder=8)
            return


def draw_clade(ax, clade, angles, radii, placed_support: list[tuple[float, float]]) -> None:
    radius = radii[clade]
    if not clade.clades:
        return
    child_angles = [angles[child] for child in clade.clades]
    draw_arc(ax, radius, min(child_angles), max(child_angles), color="black", lw=1.65, solid_capstyle="round", zorder=3)
    label = high_confidence_support_label(clade)
    if label and support_count(clade) >= 2:
        place_support_label(ax, label, angles[clade], radius, placed_support)
    for child in clade.clades:
        draw_radial(ax, radius, radii[child], angles[child], color="black", lw=1.65, solid_capstyle="round", zorder=3)
        draw_clade(ax, child, angles, radii, placed_support)


def build_color_map(values: list[str], preferred: dict[str, str] | None = None) -> dict[str, str]:
    preferred = preferred or {}
    ordered = [value for value in sorted(set(values)) if value]
    palette = list(plt.get_cmap("tab20").colors) + list(plt.get_cmap("Set3").colors)
    color_map: dict[str, str] = {}
    for value in ordered:
        if value in preferred:
            color_map[value] = preferred[value]
        else:
            color = palette[len(color_map) % len(palette)]
            color_map[value] = matplotlib.colors.to_hex(color)
    return color_map


def draw_tip_label(ax, theta: float, label: str, radius: float) -> None:
    x, y = polar_xy(radius, theta)
    deg = normalized_degrees(theta)
    if -90 <= deg <= 90:
        rotation = deg
        ha = "left"
    else:
        rotation = deg + 180
        ha = "right"
    ax.text(x, y, label, rotation=rotation, rotation_mode="anchor", ha=ha, va="center", fontsize=10.2, fontweight="bold", color="black", clip_on=False, zorder=9)


def draw_annotations(ax, tips, angles, radii, metadata, sector_width, country_colors, source_colors) -> tuple[list[str], list[str]]:
    countries_seen: list[str] = []
    sources_seen: list[str] = []
    ring_inner = 0.79
    ring_outer = 0.91
    label_radius = 1.005
    source_radius = 0.675
    for tip in tips:
        strain, country, source = metadata_for_tip(tip.name, metadata)
        if country not in countries_seen:
            countries_seen.append(country)
        if source not in sources_seen:
            sources_seen.append(source)
        theta = angles[tip]
        draw_radial(ax, radii[tip], source_radius, theta, color="black", lw=1.05, alpha=0.92, zorder=2)
        sx, sy = polar_xy(source_radius, theta)
        ax.scatter([sx], [sy], s=58, color=source_colors.get(source, "#2b2b2b"), edgecolor="white", linewidth=0.55, zorder=6)
        center_deg = math.degrees(theta)
        half_deg = math.degrees(sector_width) * 0.44
        ax.add_patch(
            Wedge(
                (0, 0),
                ring_outer,
                center_deg - half_deg,
                center_deg + half_deg,
                width=ring_outer - ring_inner,
                facecolor=country_colors.get(country, "#bdbdbd"),
                edgecolor="white",
                linewidth=0.65,
                zorder=1,
            )
        )
        draw_tip_label(ax, theta, strain, label_radius)
    return countries_seen, sources_seen


def collect_tree_values(tree_paths: list[Path], metadata: dict[str, dict[str, str]]) -> tuple[list[str], list[str]]:
    countries: list[str] = []
    sources: list[str] = []
    for path in tree_paths:
        tree = Phylo.read(path, "newick")
        for tip in tree.get_terminals():
            _strain, country, source = metadata_for_tip(tip.name, metadata)
            countries.append(country)
            sources.append(source)
    return countries, sources


def draw_tree(ax, tree_path: Path, metadata, country_colors, source_colors) -> tuple[list[str], list[str]]:
    tree = Phylo.read(tree_path, "newick")
    angles, radii, tips, sector_width = circular_layout(tree)
    placed_support: list[tuple[float, float]] = []
    draw_clade(ax, tree.root, angles, radii, placed_support)
    countries_seen, sources_seen = draw_annotations(ax, tips, angles, radii, metadata, sector_width, country_colors, source_colors)
    ax.set_aspect("equal")
    ax.set_xlim(-1.44, 1.44)
    ax.set_ylim(-1.48, 1.48)
    ax.axis("off")
    return countries_seen, sources_seen


def write_tree_figure(outdir: Path, core_tree: Path | None, snp_tree: Path | None, metadata: dict[str, dict[str, str]], dpi: int) -> Path | None:
    tree_paths = [path for path in [core_tree, snp_tree] if path and path.is_file()]
    if not tree_paths:
        return None
    countries, sources = collect_tree_values(tree_paths, metadata)
    country_colors = build_color_map(countries, {"Not reported": "#a6cee3"})
    source_colors = build_color_map(sources, {"NA": "#2b2b2b"})
    if len(tree_paths) == 1:
        fig = plt.figure(figsize=(10.2, 9.15), dpi=dpi)
        axes = [fig.add_axes([0.08, 0.055, 0.76, 0.865])]
        legend_anchor_x = 0.86
    else:
        fig = plt.figure(figsize=(20.4, 9.15), dpi=dpi)
        axes = [fig.add_axes([0.035, 0.055, 0.380, 0.865]), fig.add_axes([0.585, 0.055, 0.380, 0.865])]
        legend_anchor_x = 0.500
    seen_countries: list[str] = []
    seen_sources: list[str] = []
    titles = ["Core-genome phylogeny", "Core-SNP phylogeny"]
    for idx, (ax, tree_path) in enumerate(zip(axes, tree_paths)):
        c_seen, s_seen = draw_tree(ax, tree_path, metadata, country_colors, source_colors)
        seen_countries.extend(c_seen)
        seen_sources.extend(s_seen)
        ax.text(0.00, 1.025, chr(ord("A") + idx), transform=ax.transAxes, ha="left", va="bottom", fontsize=18, fontweight="bold")
        ax.text(0.06, 1.025, titles[idx], transform=ax.transAxes, ha="left", va="bottom", fontsize=15, fontweight="bold")
    source_handles = [
        mlines.Line2D([], [], marker="o", linestyle="None", markersize=8.0, markerfacecolor=source_colors.get(source, "#2b2b2b"), markeredgecolor="none", label=source)
        for source in sorted(set(seen_sources))
    ]
    country_handles = [
        Patch(facecolor=country_colors.get(country, "#bdbdbd"), edgecolor="none", label=country)
        for country in sorted(set(seen_countries))
    ]
    fig.legend(handles=source_handles, title="Source", frameon=False, fontsize=8.4, title_fontsize=10.5, loc="upper center", bbox_to_anchor=(legend_anchor_x, 0.835), borderaxespad=0.0)
    fig.legend(handles=country_handles, title="Country", frameon=False, fontsize=8.4, title_fontsize=10.5, loc="upper center", bbox_to_anchor=(legend_anchor_x, 0.405), borderaxespad=0.0)
    output = outdir / "Figure_core_snp_phylogenies"
    save_figure(fig, output, dpi)
    plt.close(fig)
    return output.with_suffix(".tiff")


def parse_iqtree_model(treefile: Path | None) -> str:
    if not treefile:
        return "not available"
    iqtree = treefile.with_suffix(".iqtree")
    if not iqtree.is_file():
        return "not available"
    patterns = [
        re.compile(r"Best-fit model according to BIC:\s*(.+)"),
        re.compile(r"Best-fit model:\s*(.+)"),
        re.compile(r"Model of substitution:\s*(.+)"),
    ]
    for line in iqtree.read_text(errors="replace").splitlines():
        for pattern in patterns:
            match = pattern.search(line)
            if match:
                return match.group(1).strip()
    return "not available"


def write_captions(outdir: Path, pangenome_figure: Path | None, tree_figure: Path | None, core_tree: Path | None, snp_tree: Path | None, reps: int) -> None:
    lines: list[str] = []
    if pangenome_figure:
        lines.append(
            "Pangenome accumulation curves. Curves show conserved genes, new genes, pan-genome size, and unique genes across randomized genome addition orders. "
            f"Points show mean values across {reps:,} random genome-order permutations and vertical bars show 95% permutation intervals. Dashed red lines indicate power-law fits."
        )
    if tree_figure:
        core_model = parse_iqtree_model(core_tree)
        snp_model = parse_iqtree_model(snp_tree)
        lines.append(
            "Phylogenetic relationships among genomes. The core-genome maximum-likelihood tree was reconstructed from the pangenome core alignment using IQ-TREE "
            f"(ModelFinder model: {core_model}). The strict core-SNP tree was used as a robustness comparison "
            f"(ModelFinder model: {snp_model}). Branch support was evaluated using ultrafast bootstrap and SH-aLRT replicates. "
            "Node labels show ultrafast bootstrap support (%) only for branches meeting UFBoot >= 95 and SH-aLRT >= 80. Tip annotations indicate source and country from FetchM/FetchM2 metadata when available."
        )
    if lines:
        (outdir / "figure_captions.txt").write_text("\n\n".join(lines) + "\n")


def main() -> None:
    args = parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.linewidth": 1.4,
            "savefig.facecolor": "white",
            "figure.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )
    datasets: list[tuple[str, Path]] = []
    if args.panaroo_gpa and args.panaroo_gpa.is_file():
        datasets.append(("Panaroo", args.panaroo_gpa))
    if args.roary_gpa and args.roary_gpa.is_file():
        datasets.append(("Roary", args.roary_gpa))
    pangenome_figure = write_pangenome_figure(args.outdir, datasets, args.reps, args.seed, args.dpi)
    metadata = read_metadata(args.metadata)
    tree_figure = write_tree_figure(args.outdir, args.core_tree, args.snp_tree, metadata, args.dpi)
    write_captions(args.outdir, pangenome_figure, tree_figure, args.core_tree, args.snp_tree, args.reps)


if __name__ == "__main__":
    main()


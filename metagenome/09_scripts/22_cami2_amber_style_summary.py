#!/usr/bin/env python3
"""Create AMBER-ready binning files and AMBER-style CAMI2 MAG summaries."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import shutil
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = "cami2_toy_mouse_gut"
DEFAULT_ASSIGNMENTS = (
    ROOT
    / "08_reports/mag_biological_validation/cami2_toy_mouse_gut_alignment_truth_scoring_contig_assignments.tsv"
)
DEFAULT_ALIGNMENT_JSON = (
    ROOT / "08_reports/mag_biological_validation/cami2_toy_mouse_gut_alignment_truth_scoring.json"
)
DEFAULT_RESULT_DIR = (
    ROOT
    / "07_results/_mag_biological_validation/cami2_toy_mouse_gut/mag/pilot_sample0_run_001"
)
DEFAULT_OUTDIR = ROOT / "08_reports/mag_biological_validation"
DEFAULT_REGISTRY = ROOT / "01_metadata/_mag_biological_validation/mag_candidate_registry.tsv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Convert CAMI2 alignment-transferred labels into AMBER-ready CAMI "
            "binning files and AMBER-style purity/completeness summaries."
        )
    )
    parser.add_argument("--assignments", type=Path, default=DEFAULT_ASSIGNMENTS, help="Contig assignment TSV from script 21.")
    parser.add_argument("--alignment-json", type=Path, default=DEFAULT_ALIGNMENT_JSON, help="JSON report from script 21.")
    parser.add_argument("--result-dir", type=Path, default=DEFAULT_RESULT_DIR, help="nf-core/mag pilot result directory.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="MAG candidate registry TSV.")
    parser.add_argument("--sample-id", default="CAMI2MG00_alignment_transfer", help="Sample ID for CAMI-format output headers.")
    parser.add_argument("--min-purity", type=float, default=0.90, help="Purity threshold for recovered-bin counts.")
    parser.add_argument("--min-completeness", type=float, default=0.50, help="Completeness threshold for recovered-bin counts.")
    parser.add_argument("--high-completeness", type=float, default=0.90, help="High completeness threshold for stringent counts.")
    parser.add_argument("--min-bin-labeled-bp", type=int, default=100_000, help="Minimum labeled bp for interpretable bin counts.")
    parser.add_argument("--update-registry", action="store_true", help="Update CAMI2 row in the MAG candidate registry.")
    parser.add_argument("--json", action="store_true", help="Print JSON summary to stdout.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def workspace_usage_gb(path: Path) -> float:
    result = subprocess.run(["du", "-s", "-B1", str(path)], check=True, text=True, capture_output=True)
    size = int(result.stdout.split()[0])
    return round(size / (1024**3), 3)


def open_text(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt")
    return path.open("rt")


def strip_fasta_suffix(path: Path) -> str:
    name = path.name
    for suffix in (".fa.gz", ".fasta.gz", ".fna.gz", ".fa", ".fasta", ".fna"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return path.stem


def read_fasta_lengths(path: Path) -> dict[str, int]:
    lengths: dict[str, int] = {}
    current = ""
    size = 0
    with open_text(path) as handle:
        for line in handle:
            if line.startswith(">"):
                if current:
                    lengths[current] = size
                current = line[1:].strip().split()[0]
                size = 0
            else:
                size += len(line.strip())
    if current:
        lengths[current] = size
    return lengths


def locate_bins(result_dir: Path) -> list[Path]:
    bins_dir = result_dir / "GenomeBinning/MetaBAT2/bins"
    candidates = sorted(bins_dir.glob("*.fa.gz")) + sorted(bins_dir.glob("*.fasta.gz"))
    if not candidates:
        raise SystemExit(f"No MetaBAT2 bin FASTA files found under {bins_dir}")
    return candidates


def load_assignments(path: Path) -> dict[str, dict[str, object]]:
    if not path.exists():
        raise SystemExit(f"Assignment TSV does not exist: {path}")
    assignments: dict[str, dict[str, object]] = {}
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for row in reader:
            contig_id = row["contig_id"]
            length = int(row.get("length") or 0)
            status = row.get("status", "")
            genome_id = row.get("genome_id", "")
            tax_id = row.get("tax_id", "")
            assignments[contig_id] = {
                "status": status,
                "length": length,
                "genome_id": genome_id,
                "tax_id": tax_id,
            }
    if not assignments:
        raise SystemExit(f"No assignments parsed from {path}")
    return assignments


def load_predicted_bins(bin_paths: list[Path]) -> dict[str, dict[str, int]]:
    bins: dict[str, dict[str, int]] = {}
    for path in bin_paths:
        bins[strip_fasta_suffix(path)] = read_fasta_lengths(path)
    return bins


def write_cami_binning(path: Path, sample_id: str, rows: list[tuple[str, str, str | None, int | None]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    include_tax_len = any(tax_id is not None or length is not None for _, _, tax_id, length in rows)
    with path.open("w", newline="") as handle:
        handle.write("@Version:0.9.1\n")
        handle.write(f"@SampleID:{sample_id}\n")
        if include_tax_len:
            handle.write("@@SEQUENCEID\tBINID\tTAXID\tLENGTH\n")
            for seq_id, bin_id, tax_id, length in rows:
                handle.write(f"{seq_id}\t{bin_id}\t{tax_id or ''}\t{length or ''}\n")
        else:
            handle.write("@@SEQUENCEID\tBINID\n")
            for seq_id, bin_id, _, _ in rows:
                handle.write(f"{seq_id}\t{bin_id}\n")


def write_tsv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def f1_score(precision: float, recall: float) -> float:
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def compute_metrics(
    assignments: dict[str, dict[str, object]],
    predicted_bins: dict[str, dict[str, int]],
    min_bin_labeled_bp: int,
    min_purity: float,
    min_completeness: float,
    high_completeness: float,
) -> tuple[dict[str, object], list[dict[str, object]], list[dict[str, object]], list[tuple[str, str, str | None, int | None]], list[tuple[str, str, str | None, int | None]]]:
    assigned_lengths = {
        contig_id: int(row["length"])
        for contig_id, row in assignments.items()
        if row.get("status") == "assigned" and row.get("genome_id")
    }
    truth_genome_bp: Counter[str] = Counter()
    truth_genome_tax: dict[str, Counter[str]] = defaultdict(Counter)
    for contig_id, length in assigned_lengths.items():
        genome_id = str(assignments[contig_id]["genome_id"])
        tax_id = str(assignments[contig_id].get("tax_id", ""))
        truth_genome_bp[genome_id] += length
        if tax_id:
            truth_genome_tax[genome_id][tax_id] += length

    contig_to_bin: dict[str, str] = {}
    for bin_id, contigs in predicted_bins.items():
        for contig_id in contigs:
            contig_to_bin[contig_id] = bin_id

    truth_rows: list[tuple[str, str, str | None, int | None]] = []
    for contig_id in sorted(assigned_lengths):
        row = assignments[contig_id]
        truth_rows.append((contig_id, str(row["genome_id"]), str(row.get("tax_id", "")), int(row["length"])))

    prediction_rows: list[tuple[str, str, str | None, int | None]] = []
    genome_by_bin_bp: dict[str, Counter[str]] = defaultdict(Counter)
    bin_by_genome_bp: dict[str, Counter[str]] = defaultdict(Counter)
    binned_assigned_bp = 0
    binned_unassigned_bp = 0
    for bin_id, contigs in predicted_bins.items():
        for contig_id, length in contigs.items():
            assignment = assignments.get(contig_id, {})
            if assignment.get("status") == "assigned" and assignment.get("genome_id"):
                genome_id = str(assignment["genome_id"])
                genome_by_bin_bp[genome_id][bin_id] += length
                bin_by_genome_bp[bin_id][genome_id] += length
                binned_assigned_bp += length
                prediction_rows.append((contig_id, bin_id, None, None))
            else:
                binned_unassigned_bp += length

    bin_metrics: list[dict[str, object]] = []
    for bin_id, contigs in sorted(predicted_bins.items()):
        genome_counter = bin_by_genome_bp.get(bin_id, Counter())
        labeled_bp = sum(genome_counter.values())
        total_bp = sum(contigs.values())
        dominant_genome = ""
        dominant_bp = 0
        dominant_tax = ""
        if genome_counter:
            dominant_genome, dominant_bp = genome_counter.most_common(1)[0]
            if truth_genome_tax[dominant_genome]:
                dominant_tax = truth_genome_tax[dominant_genome].most_common(1)[0][0]
        purity = dominant_bp / labeled_bp if labeled_bp else 0.0
        completeness = dominant_bp / truth_genome_bp[dominant_genome] if dominant_genome and truth_genome_bp[dominant_genome] else 0.0
        metric_f1 = f1_score(purity, completeness)
        bin_metrics.append(
            {
                "bin_id": bin_id,
                "contigs_total": len(contigs),
                "bp_total": total_bp,
                "bp_assigned_labeled": labeled_bp,
                "bp_unassigned_or_ambiguous": total_bp - labeled_bp,
                "dominant_genome_id": dominant_genome,
                "dominant_tax_id": dominant_tax,
                "dominant_genome_bp_in_bin": dominant_bp,
                "truth_genome_bp_in_pilot": truth_genome_bp.get(dominant_genome, 0),
                "purity": round(purity, 6),
                "completeness": round(completeness, 6),
                "contamination_proxy": round(1.0 - purity, 6) if labeled_bp else 0.0,
                "f1": round(metric_f1, 6),
                "interpretable": labeled_bp >= min_bin_labeled_bp,
                "recovered_at_threshold": labeled_bp >= min_bin_labeled_bp and purity >= min_purity and completeness >= min_completeness,
                "high_completeness_at_threshold": labeled_bp >= min_bin_labeled_bp and purity >= min_purity and completeness >= high_completeness,
            }
        )

    genome_metrics: list[dict[str, object]] = []
    for genome_id, truth_bp in sorted(truth_genome_bp.items(), key=lambda item: (-item[1], item[0])):
        bins_for_genome = genome_by_bin_bp.get(genome_id, Counter())
        best_bin = ""
        best_bp = 0
        if bins_for_genome:
            best_bin, best_bp = bins_for_genome.most_common(1)[0]
        best_bin_labeled_bp = sum(bin_by_genome_bp.get(best_bin, Counter()).values()) if best_bin else 0
        purity = best_bp / best_bin_labeled_bp if best_bin_labeled_bp else 0.0
        completeness = best_bp / truth_bp if truth_bp else 0.0
        metric_f1 = f1_score(purity, completeness)
        tax_id = truth_genome_tax[genome_id].most_common(1)[0][0] if truth_genome_tax[genome_id] else ""
        genome_metrics.append(
            {
                "genome_id": genome_id,
                "tax_id": tax_id,
                "truth_bp_in_pilot": truth_bp,
                "best_bin_id": best_bin,
                "best_bin_bp_for_genome": best_bp,
                "best_bin_labeled_bp": best_bin_labeled_bp,
                "purity": round(purity, 6),
                "completeness": round(completeness, 6),
                "f1": round(metric_f1, 6),
                "recovered_at_threshold": purity >= min_purity and completeness >= min_completeness,
                "high_completeness_at_threshold": purity >= min_purity and completeness >= high_completeness,
            }
        )

    recovered_bins = sum(1 for row in bin_metrics if row["recovered_at_threshold"])
    high_completeness_bins = sum(1 for row in bin_metrics if row["high_completeness_at_threshold"])
    recovered_genomes = sum(1 for row in genome_metrics if row["recovered_at_threshold"])
    high_completeness_genomes = sum(1 for row in genome_metrics if row["high_completeness_at_threshold"])
    interpretable_bins = sum(1 for row in bin_metrics if row["interpretable"])
    summary = {
        "assigned_truth_contigs": len(assigned_lengths),
        "assigned_truth_bp": sum(assigned_lengths.values()),
        "truth_genomes": len(truth_genome_bp),
        "predicted_bins": len(predicted_bins),
        "prediction_rows_assigned": len(prediction_rows),
        "binned_assigned_bp": binned_assigned_bp,
        "binned_unassigned_or_ambiguous_bp": binned_unassigned_bp,
        "binned_assigned_bp_fraction_of_truth": round(binned_assigned_bp / sum(assigned_lengths.values()), 6) if assigned_lengths else 0.0,
        "interpretable_bins": interpretable_bins,
        "recovered_bins_at_threshold": recovered_bins,
        "high_completeness_bins_at_threshold": high_completeness_bins,
        "recovered_genomes_at_threshold": recovered_genomes,
        "high_completeness_genomes_at_threshold": high_completeness_genomes,
        "best_bin_f1": max((float(row["f1"]) for row in bin_metrics), default=0.0),
        "best_bin_completeness": max((float(row["completeness"]) for row in bin_metrics), default=0.0),
        "best_bin_purity": max((float(row["purity"]) for row in bin_metrics), default=0.0),
    }
    return summary, bin_metrics, genome_metrics, truth_rows, prediction_rows


def write_markdown(path: Path, report: dict[str, object], bin_metrics: list[dict[str, object]], genome_metrics: list[dict[str, object]]) -> None:
    summary = report["summary"]
    thresholds = report["thresholds"]
    top_bins = sorted(bin_metrics, key=lambda row: (float(row["f1"]), float(row["completeness"])), reverse=True)[:10]
    top_genomes = sorted(genome_metrics, key=lambda row: (float(row["f1"]), float(row["completeness"])), reverse=True)[:10]
    lines = [
        "# CAMI2 Sample 0 AMBER-Style MAG Summary",
        "",
        f"Status: `{report['status']}`",
        "",
        f"Official AMBER available: `{report['official_amber_available']}`",
        "",
        "## Scope",
        "",
        "This report converts alignment-transferred CAMI2 sample-0 labels into AMBER-ready CAMI binning files and computes AMBER-style purity, completeness, contamination-proxy, and F1 values.",
        "",
        "It is not official CAMI AMBER output because `amber.py` was not available in this environment.",
        "",
        "## Summary",
        "",
        f"- Assigned truth contigs: `{summary['assigned_truth_contigs']}`",
        f"- Assigned truth bp: `{summary['assigned_truth_bp']}`",
        f"- Truth genomes represented in pilot assembly: `{summary['truth_genomes']}`",
        f"- Predicted bins: `{summary['predicted_bins']}`",
        f"- Interpretable bins: `{summary['interpretable_bins']}`",
        f"- Recovered bins at purity >= {thresholds['min_purity']} and completeness >= {thresholds['min_completeness']}: `{summary['recovered_bins_at_threshold']}`",
        f"- Recovered genomes at purity >= {thresholds['min_purity']} and completeness >= {thresholds['min_completeness']}: `{summary['recovered_genomes_at_threshold']}`",
        f"- High-completeness bins at purity >= {thresholds['min_purity']} and completeness >= {thresholds['high_completeness']}: `{summary['high_completeness_bins_at_threshold']}`",
        f"- Best bin F1: `{summary['best_bin_f1']}`",
        "",
        "## AMBER-Ready Files",
        "",
        f"- Truth binning: `{report['outputs']['truth_binning']}`",
        f"- Prediction binning: `{report['outputs']['prediction_binning']}`",
        "",
        "These files use pilot MEGAHIT contig IDs after alignment-based label transfer, so they are intended as a derived validation artifact.",
        "",
        "## Top Predicted Bins",
        "",
        "| Bin | Dominant genome | Purity | Completeness | F1 | Labeled bp |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in top_bins:
        lines.append(
            "| `{bin_id}` | `{dominant_genome_id}` | {purity} | {completeness} | {f1} | {bp_assigned_labeled} |".format(
                **row
            )
        )
    lines.extend(["", "## Top Truth Genomes", "", "| Genome | Best bin | Purity | Completeness | F1 | Truth bp |", "| --- | --- | ---: | ---: | ---: | ---: |"])
    for row in top_genomes:
        lines.append(
            "| `{genome_id}` | `{best_bin_id}` | {purity} | {completeness} | {f1} | {truth_bp_in_pilot} |".format(
                **row
            )
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "The workspace can now evaluate the CAMI2 sample-0 pilot at bin and genome levels using alignment-transferred truth labels. This is sufficient for a bounded biological validation gate and for deciding whether scaling beyond sample 0 is worthwhile.",
            "",
            "The result remains `PASS_WITH_LIMITATIONS` because these metrics are derived from transferred labels and are not official AMBER output. They should not be reported as CheckM completeness, CheckM contamination, GTDB-Tk taxonomy, or publication-grade MAG quality.",
            "",
            "## Next Action",
            "",
            str(report["next_action"]),
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def update_registry(registry: Path, report: dict[str, object]) -> None:
    with registry.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fieldnames = reader.fieldnames or []
        rows = list(reader)
    for row in rows:
        if row.get("candidate_id") == PROJECT_ID:
            row["status"] = report["status"]
            row["truth_set_or_claim"] = (
                "CAMI2 sample-0 AMBER-style proxy scoring is available with AMBER-ready derived truth/prediction files. "
                "Official AMBER has not been run."
            )
            row["expected_outputs"] = (
                f"{report['summary']['recovered_bins_at_threshold']} bins recovered at workspace threshold; "
                f"{report['summary']['recovered_genomes_at_threshold']} genomes recovered at workspace threshold; "
                f"best bin F1={report['summary']['best_bin_f1']}."
            )
            row["selection_decision"] = (
                "Primary MAG biological-validation benchmark remains useful; formal AMBER or cautious scaling can be planned next."
            )
            row["next_action"] = report["next_action"]
            row["notes"] = (
                "AMBER-style report: 08_reports/mag_biological_validation/"
                "cami2_toy_mouse_gut_amber_style_summary.md. "
                "Derived CAMI-format files are AMBER-ready but not official AMBER output."
            )
    with registry.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    args = parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    official_amber = shutil.which("amber.py") is not None
    assignments = load_assignments(args.assignments)
    predicted_bins = load_predicted_bins(locate_bins(args.result_dir))
    summary, bin_metrics, genome_metrics, truth_rows, prediction_rows = compute_metrics(
        assignments=assignments,
        predicted_bins=predicted_bins,
        min_bin_labeled_bp=args.min_bin_labeled_bp,
        min_purity=args.min_purity,
        min_completeness=args.min_completeness,
        high_completeness=args.high_completeness,
    )

    base = "cami2_toy_mouse_gut_amber_style"
    truth_binning = args.outdir / f"{base}_truth_pilot_assigned.binning"
    prediction_binning = args.outdir / f"{base}_prediction_metabat2_assigned.binning"
    bin_tsv = args.outdir / f"{base}_bin_metrics.tsv"
    genome_tsv = args.outdir / f"{base}_genome_metrics.tsv"
    json_path = args.outdir / f"{base}_summary.json"
    md_path = args.outdir / f"{base}_summary.md"

    write_cami_binning(truth_binning, args.sample_id, truth_rows)
    write_cami_binning(prediction_binning, args.sample_id, prediction_rows)
    write_tsv(
        bin_tsv,
        bin_metrics,
        [
            "bin_id",
            "contigs_total",
            "bp_total",
            "bp_assigned_labeled",
            "bp_unassigned_or_ambiguous",
            "dominant_genome_id",
            "dominant_tax_id",
            "dominant_genome_bp_in_bin",
            "truth_genome_bp_in_pilot",
            "purity",
            "completeness",
            "contamination_proxy",
            "f1",
            "interpretable",
            "recovered_at_threshold",
            "high_completeness_at_threshold",
        ],
    )
    write_tsv(
        genome_tsv,
        genome_metrics,
        [
            "genome_id",
            "tax_id",
            "truth_bp_in_pilot",
            "best_bin_id",
            "best_bin_bp_for_genome",
            "best_bin_labeled_bp",
            "purity",
            "completeness",
            "f1",
            "recovered_at_threshold",
            "high_completeness_at_threshold",
        ],
    )

    status = "PASS_WITH_LIMITATIONS"
    next_action = (
        "Use the AMBER-ready files with official AMBER when available, or scale cautiously beyond sample 0 "
        "only if the AMBER-style proxy metrics answer the biological validation question."
    )
    report = {
        "status": status,
        "timestamp_utc": now_utc(),
        "project_id": PROJECT_ID,
        "official_amber_available": official_amber,
        "scope": "AMBER-ready files plus workspace AMBER-style proxy metrics; official AMBER was not run.",
        "inputs": {
            "assignments": str(args.assignments),
            "alignment_json": str(args.alignment_json),
            "result_dir": str(args.result_dir),
        },
        "outputs": {
            "truth_binning": str(truth_binning),
            "prediction_binning": str(prediction_binning),
            "bin_metrics": str(bin_tsv),
            "genome_metrics": str(genome_tsv),
            "markdown": str(md_path),
            "json": str(json_path),
        },
        "thresholds": {
            "min_purity": args.min_purity,
            "min_completeness": args.min_completeness,
            "high_completeness": args.high_completeness,
            "min_bin_labeled_bp": args.min_bin_labeled_bp,
        },
        "summary": summary,
        "next_action": next_action,
        "workspace_gb": workspace_usage_gb(ROOT),
    }
    json_path.write_text(json.dumps({**report, "bin_metrics": bin_metrics, "genome_metrics": genome_metrics}, indent=2) + "\n")
    write_markdown(md_path, report, bin_metrics, genome_metrics)
    if args.update_registry:
        update_registry(args.registry, report)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Status: {status}")
        print(f"Report: {md_path}")


if __name__ == "__main__":
    main()

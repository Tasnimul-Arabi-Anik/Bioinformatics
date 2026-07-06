#!/usr/bin/env python3
"""Score MBARC26 MAG bins by alignment to the defined reference genomes."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import shutil
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = "mbarc26_mock_community"
DEFAULT_RESULT_DIR = ROOT / "07_results/_mag_biological_validation/mbarc26_mock_community/mag/run_001"
DEFAULT_REFERENCE_MANIFEST = ROOT / "01_metadata/_mag_biological_validation/mbarc26_reference_manifest.tsv"
DEFAULT_OUTDIR = ROOT / "08_reports/mag_biological_validation"
DEFAULT_WORKDIR = (
    ROOT
    / "07_results/_mag_biological_validation/mbarc26_mock_community/direct_truth_scoring/run_001_reference_alignment"
)
DEFAULT_REGISTRY = ROOT / "01_metadata/_mag_biological_validation/mag_candidate_registry.tsv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Align an MBARC26 nf-core/mag assembly to the 26 recorded reference FASTAs, "
            "transfer reference labels to contigs, and score MetaBAT2 bins with proxy purity/recovery metrics."
        )
    )
    parser.add_argument("--result-dir", type=Path, default=DEFAULT_RESULT_DIR, help="Completed nf-core/mag result directory.")
    parser.add_argument(
        "--reference-manifest",
        type=Path,
        default=DEFAULT_REFERENCE_MANIFEST,
        help="MBARC26 reference manifest written by script 26.",
    )
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--workdir", type=Path, default=DEFAULT_WORKDIR, help="Alignment work directory.")
    parser.add_argument("--threads", type=int, default=min(32, os.cpu_count() or 1), help="Threads for nucmer when supported.")
    parser.add_argument("--min-identity", type=float, default=95.0, help="Minimum alignment identity for delta-filter.")
    parser.add_argument("--min-alignment-length", type=int, default=200, help="Minimum alignment length for delta-filter.")
    parser.add_argument("--min-query-coverage", type=float, default=0.80, help="Minimum contig coverage by best reference.")
    parser.add_argument(
        "--min-reference-dominance",
        type=float,
        default=0.80,
        help="Minimum fraction of aligned contig bp assigned to the best reference.",
    )
    parser.add_argument("--min-bin-labeled-bp", type=int, default=100_000, help="Minimum labeled bp for interpretable bins.")
    parser.add_argument("--min-purity", type=float, default=0.90, help="Purity threshold for recovered bins/genomes.")
    parser.add_argument("--min-completeness", type=float, default=0.50, help="Completeness threshold for recovered bins/genomes.")
    parser.add_argument("--high-completeness", type=float, default=0.90, help="High-completeness threshold.")
    parser.add_argument(
        "--min-reference-assigned-bp",
        type=int,
        default=10_000,
        help="Minimum confident assembled bp for expected-reference detection.",
    )
    parser.add_argument("--max-workspace-gb", type=float, default=500.0, help="Hard workspace cap in GB.")
    parser.add_argument(
        "--max-projected-workspace-gb",
        type=float,
        default=450.0,
        help="Refuse new alignment work above this projected GB use.",
    )
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="MAG candidate registry TSV.")
    parser.add_argument("--force", action="store_true", help="Recreate prepared FASTAs and alignment outputs.")
    parser.add_argument("--skip-alignment", action="store_true", help="Reuse an existing filtered coords file.")
    parser.add_argument("--update-registry", action="store_true", help="Update the MBARC26 row in the candidate registry.")
    parser.add_argument("--json", action="store_true", help="Print the JSON report summary.")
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


def strip_fasta_suffix(path: Path) -> str:
    name = path.name
    for suffix in (".fa.gz", ".fasta.gz", ".fna.gz", ".fa", ".fasta", ".fna"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return path.stem


def locate_assembly(result_dir: Path) -> Path:
    assembly_dir = result_dir / "Assembly"
    candidates: list[Path] = []
    if assembly_dir.exists():
        for pattern in ("**/*.contigs.fa.gz", "**/*.contigs.fasta.gz", "**/*.contigs.fa", "**/*.fa.gz", "**/*.fasta.gz"):
            candidates.extend(sorted(assembly_dir.glob(pattern)))
    if not candidates:
        candidates.extend(sorted(result_dir.rglob("*contigs*.fa*")))
        candidates.extend(sorted(result_dir.rglob("*scaffolds*.fa*")))
    candidates = [path for path in candidates if path.is_file() and path.stat().st_size > 0]
    if not candidates:
        raise SystemExit(f"No non-empty assembly FASTA found under {result_dir}")
    preferred = [path for path in candidates if "MEGAHIT" in str(path).upper()]
    return preferred[0] if preferred else candidates[0]


def locate_bins(result_dir: Path) -> list[Path]:
    bins_dir = result_dir / "GenomeBinning/MetaBAT2/bins"
    candidates = sorted(bins_dir.glob("*.fa.gz")) + sorted(bins_dir.glob("*.fasta.gz"))
    candidates += sorted(bins_dir.glob("*.fa")) + sorted(bins_dir.glob("*.fasta"))
    candidates = [path for path in candidates if path.is_file() and path.stat().st_size > 0]
    if not candidates:
        raise SystemExit(f"No MetaBAT2 bin FASTA files found under {bins_dir}")
    return candidates


def load_reference_manifest(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"Reference manifest does not exist: {path}")
    with path.open(newline="") as handle:
        rows = [dict(row) for row in csv.DictReader(handle, delimiter="\t")]
    if not rows:
        raise SystemExit(f"No reference rows parsed from {path}")
    missing = [row.get("local_path", "") for row in rows if not Path(row.get("local_path", "")).is_file()]
    if missing:
        raise SystemExit("Reference FASTA files are missing; run script 26 with --download-references first:\n" + "\n".join(missing))
    return rows


def copy_fasta(src: Path, out_handle) -> None:
    opener = gzip.open if src.suffix == ".gz" else open
    with opener(src, "rt") as handle:
        shutil.copyfileobj(handle, out_handle)


def prepare_reference_fasta(
    manifest_rows: list[dict[str, str]], workdir: Path, force: bool
) -> tuple[Path, dict[str, dict[str, str]], dict[str, int], list[dict[str, object]]]:
    inputs_dir = workdir / "inputs"
    combined = inputs_dir / "mbarc26_references.fna"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    reference_labels: dict[str, dict[str, str]] = {}
    reference_bp: dict[str, int] = {}
    reference_records: list[dict[str, object]] = []

    if force and combined.exists():
        combined.unlink()
    if not combined.exists():
        with combined.open("w") as out:
            for row in manifest_rows:
                copy_fasta(Path(row["local_path"]), out)

    for row in manifest_rows:
        genome_id = row["reference_accession"]
        lengths = read_fasta_lengths(Path(row["local_path"]))
        if not lengths:
            raise SystemExit(f"No FASTA records parsed from {row['local_path']}")
        total_bp = sum(lengths.values())
        reference_bp[genome_id] = total_bp
        for contig_id in lengths:
            reference_labels[contig_id] = {
                "genome_id": genome_id,
                "organism_label": row.get("organism_label", ""),
                "phylum": row.get("expected_rank_or_taxon", ""),
                "role": row.get("role", ""),
            }
        reference_records.append(
            {
                "genome_id": genome_id,
                "organism_label": row.get("organism_label", ""),
                "phylum": row.get("expected_rank_or_taxon", ""),
                "role": row.get("role", ""),
                "expected_genome_size": int(row.get("expected_genome_size") or 0),
                "reference_bp": total_bp,
                "reference_contigs": len(lengths),
                "local_path": row.get("local_path", ""),
            }
        )
    return combined, reference_labels, reference_bp, reference_records


def prepare_uncompressed(src: Path, dest: Path, force: bool = False) -> Path:
    if dest.exists() and not force:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    opener = gzip.open if src.suffix == ".gz" else open
    with opener(src, "rb") as inp, dest.open("wb") as out:
        shutil.copyfileobj(inp, out)
    return dest


def run_command(args: list[str], log_path: Path, stdout_path: Path | None = None) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a") as log:
        log.write("$ " + " ".join(args) + "\n")
        log.flush()
        if stdout_path:
            with stdout_path.open("w") as out:
                result = subprocess.run(args, stdout=out, stderr=log, text=True)
        else:
            result = subprocess.run(args, stdout=log, stderr=log, text=True)
        log.write(f"exit_code={result.returncode}\n\n")
    if result.returncode != 0:
        raise SystemExit(f"Command failed with exit code {result.returncode}: {' '.join(args)}")


def nucmer_supports_threads() -> bool:
    result = subprocess.run(["nucmer", "-h"], text=True, capture_output=True)
    text = result.stdout + result.stderr
    return "-t" in text and "thread" in text.lower()


def run_alignment(
    reference_fasta: Path,
    query_fasta: Path,
    workdir: Path,
    threads: int,
    min_identity: float,
    min_length: int,
    force: bool,
    skip_alignment: bool,
) -> dict[str, str]:
    workdir.mkdir(parents=True, exist_ok=True)
    log_path = workdir / "alignment_commands.log"
    query_uncompressed = prepare_uncompressed(query_fasta, workdir / "inputs/mbarc26_megahit_assembly.fa", force)
    prefix = workdir / "mbarc26_assembly_vs_references"
    delta = Path(str(prefix) + ".delta")
    filtered = workdir / f"mbarc26_assembly_vs_references.i{min_identity:g}.l{min_length}.q.delta"
    coords = workdir / f"mbarc26_assembly_vs_references.i{min_identity:g}.l{min_length}.q.coords.tsv"

    for executable in ("nucmer", "delta-filter", "show-coords"):
        if not shutil.which(executable):
            raise SystemExit(f"{executable} is not available on PATH")

    if force:
        for path in (delta, filtered, coords):
            if path.exists():
                path.unlink()

    if not skip_alignment:
        if not delta.exists():
            nucmer_cmd = ["nucmer", "--maxmatch"]
            if nucmer_supports_threads():
                nucmer_cmd.extend(["-t", str(threads)])
            else:
                with log_path.open("a") as log:
                    log.write("NOTE: installed nucmer does not support -t/threads; running without thread option.\n")
            nucmer_cmd.extend(["-p", str(prefix), str(reference_fasta), str(query_uncompressed)])
            run_command(nucmer_cmd, log_path)
        if not filtered.exists():
            run_command(
                ["delta-filter", "-q", "-i", str(min_identity), "-l", str(min_length), str(delta)],
                log_path,
                stdout_path=filtered,
            )
        if not coords.exists():
            run_command(["show-coords", "-THcl", str(filtered)], log_path, stdout_path=coords)

    if not coords.exists():
        raise SystemExit(f"Filtered coords file does not exist: {coords}")
    return {
        "reference_fasta": str(reference_fasta),
        "query_fasta": str(query_uncompressed),
        "delta": str(delta),
        "filtered_delta": str(filtered),
        "coords": str(coords),
        "log": str(log_path),
    }


def merge_intervals(intervals: list[tuple[int, int]]) -> int:
    if not intervals:
        return 0
    intervals = sorted((min(a, b), max(a, b)) for a, b in intervals)
    merged: list[tuple[int, int]] = []
    for start, end in intervals:
        if not merged or start > merged[-1][1] + 1:
            merged.append((start, end))
        else:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
    return sum(end - start + 1 for start, end in merged)


def parse_coords(
    coords: Path,
    reference_labels: dict[str, dict[str, str]],
    query_lengths: dict[str, int],
    min_query_coverage: float,
    min_reference_dominance: float,
) -> tuple[dict[str, dict[str, object]], dict[str, object]]:
    total_intervals: dict[str, list[tuple[int, int]]] = defaultdict(list)
    reference_intervals: dict[str, dict[str, list[tuple[int, int]]]] = defaultdict(lambda: defaultdict(list))
    reference_info: dict[str, dict[str, str]] = {}
    alignment_rows = 0
    rows_without_label = 0

    with coords.open() as handle:
        for line in handle:
            if not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) < 13:
                continue
            try:
                q_start = int(fields[2])
                q_end = int(fields[3])
            except ValueError:
                continue
            ref_id = fields[-2]
            query_id = fields[-1]
            label = reference_labels.get(ref_id)
            if not label:
                rows_without_label += 1
                continue
            genome_id = label["genome_id"]
            interval = (min(q_start, q_end), max(q_start, q_end))
            total_intervals[query_id].append(interval)
            reference_intervals[query_id][genome_id].append(interval)
            reference_info[genome_id] = label
            alignment_rows += 1

    assignments: dict[str, dict[str, object]] = {}
    assigned = 0
    assigned_bp = 0
    aligned_bp = 0
    ambiguous = 0
    for query_id, q_len in query_lengths.items():
        total_bp = merge_intervals(total_intervals.get(query_id, []))
        if total_bp == 0:
            assignments[query_id] = {
                "status": "unaligned",
                "length": q_len,
                "aligned_bp": 0,
                "best_reference_bp": 0,
                "query_coverage": 0.0,
                "reference_dominance": 0.0,
                "genome_id": "",
                "organism_label": "",
                "phylum": "",
                "candidate_genome_id": "",
            }
            continue

        aligned_bp += total_bp
        best_reference = ""
        best_bp = 0
        for genome_id, intervals in reference_intervals[query_id].items():
            bp = merge_intervals(intervals)
            if bp > best_bp:
                best_reference = genome_id
                best_bp = bp
        query_coverage = best_bp / q_len if q_len else 0.0
        dominance = best_bp / total_bp if total_bp else 0.0
        confident = query_coverage >= min_query_coverage and dominance >= min_reference_dominance
        label = reference_info.get(best_reference, {})
        if confident:
            assigned += 1
            assigned_bp += q_len
        else:
            ambiguous += 1
        assignments[query_id] = {
            "status": "assigned" if confident else "ambiguous_or_partial",
            "length": q_len,
            "aligned_bp": total_bp,
            "best_reference_bp": best_bp,
            "query_coverage": round(query_coverage, 4),
            "reference_dominance": round(dominance, 4),
            "genome_id": best_reference if confident else "",
            "organism_label": label.get("organism_label", "") if confident else "",
            "phylum": label.get("phylum", "") if confident else "",
            "candidate_genome_id": best_reference,
            "candidate_organism_label": label.get("organism_label", ""),
            "candidate_phylum": label.get("phylum", ""),
        }

    summary = {
        "alignment_rows_with_labels": alignment_rows,
        "alignment_rows_without_reference_label": rows_without_label,
        "query_contigs": len(query_lengths),
        "aligned_contigs": sum(1 for item in assignments.values() if item["aligned_bp"]),
        "assigned_contigs": assigned,
        "ambiguous_or_partial_contigs": ambiguous,
        "unaligned_contigs": sum(1 for item in assignments.values() if item["status"] == "unaligned"),
        "query_total_bp": sum(query_lengths.values()),
        "aligned_query_bp": aligned_bp,
        "assigned_query_bp": assigned_bp,
    }
    summary["aligned_query_bp_fraction"] = round(aligned_bp / summary["query_total_bp"], 6) if summary["query_total_bp"] else 0.0
    summary["assigned_query_bp_fraction"] = round(assigned_bp / summary["query_total_bp"], 6) if summary["query_total_bp"] else 0.0
    return assignments, summary


def load_bin_contigs(bin_paths: list[Path]) -> dict[str, dict[str, int]]:
    bins: dict[str, dict[str, int]] = {}
    for path in bin_paths:
        bins[strip_fasta_suffix(path)] = read_fasta_lengths(path)
    return bins


def f1_score(precision: float, recall: float) -> float:
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def score_bins(
    bins: dict[str, dict[str, int]],
    assignments: dict[str, dict[str, object]],
    reference_bp: dict[str, int],
    reference_records: list[dict[str, object]],
    min_bin_labeled_bp: int,
    min_purity: float,
    min_completeness: float,
    high_completeness: float,
    min_reference_assigned_bp: int,
) -> tuple[dict[str, object], list[dict[str, object]], list[dict[str, object]]]:
    reference_names = {str(row["genome_id"]): str(row["organism_label"]) for row in reference_records}
    reference_phyla = {str(row["genome_id"]): str(row["phylum"]) for row in reference_records}
    assigned_reference_bp: Counter[str] = Counter()
    assigned_reference_contigs: Counter[str] = Counter()
    for contig_id, assignment in assignments.items():
        if assignment.get("status") != "assigned" or not assignment.get("genome_id"):
            continue
        genome_id = str(assignment["genome_id"])
        assigned_reference_bp[genome_id] += int(assignment.get("length") or 0)
        assigned_reference_contigs[genome_id] += 1

    bin_by_reference_bp: dict[str, Counter[str]] = defaultdict(Counter)
    reference_by_bin_bp: dict[str, Counter[str]] = defaultdict(Counter)
    binned_assigned_bp = 0
    binned_unassigned_or_ambiguous_bp = 0
    for bin_id, contigs in bins.items():
        for contig_id, length in contigs.items():
            assignment = assignments.get(contig_id, {})
            if assignment.get("status") == "assigned" and assignment.get("genome_id"):
                genome_id = str(assignment["genome_id"])
                bin_by_reference_bp[bin_id][genome_id] += length
                reference_by_bin_bp[genome_id][bin_id] += length
                binned_assigned_bp += length
            else:
                binned_unassigned_or_ambiguous_bp += length

    bin_metrics: list[dict[str, object]] = []
    for bin_id, contigs in sorted(bins.items()):
        genome_counter = bin_by_reference_bp.get(bin_id, Counter())
        labeled_bp = sum(genome_counter.values())
        total_bp = sum(contigs.values())
        dominant_genome = ""
        dominant_bp = 0
        if genome_counter:
            dominant_genome, dominant_bp = genome_counter.most_common(1)[0]
        purity = dominant_bp / labeled_bp if labeled_bp else 0.0
        completeness = dominant_bp / reference_bp[dominant_genome] if dominant_genome and reference_bp.get(dominant_genome) else 0.0
        metric_f1 = f1_score(purity, completeness)
        bin_metrics.append(
            {
                "bin_id": bin_id,
                "contigs_total": len(contigs),
                "bp_total": total_bp,
                "bp_assigned_labeled": labeled_bp,
                "bp_unassigned_or_ambiguous": total_bp - labeled_bp,
                "dominant_reference_id": dominant_genome,
                "dominant_organism_label": reference_names.get(dominant_genome, ""),
                "dominant_phylum": reference_phyla.get(dominant_genome, ""),
                "dominant_reference_bp_in_bin": dominant_bp,
                "reference_bp": reference_bp.get(dominant_genome, 0),
                "purity": round(purity, 6),
                "completeness_proxy": round(completeness, 6),
                "contamination_proxy": round(1.0 - purity, 6) if labeled_bp else 0.0,
                "f1_proxy": round(metric_f1, 6),
                "interpretable": labeled_bp >= min_bin_labeled_bp,
                "recovered_at_threshold": labeled_bp >= min_bin_labeled_bp and purity >= min_purity and completeness >= min_completeness,
                "high_completeness_at_threshold": labeled_bp >= min_bin_labeled_bp and purity >= min_purity and completeness >= high_completeness,
            }
        )

    reference_metrics: list[dict[str, object]] = []
    for row in sorted(reference_records, key=lambda item: str(item["genome_id"])):
        genome_id = str(row["genome_id"])
        truth_bp = int(reference_bp.get(genome_id, 0))
        bins_for_genome = reference_by_bin_bp.get(genome_id, Counter())
        best_bin = ""
        best_bp = 0
        if bins_for_genome:
            best_bin, best_bp = bins_for_genome.most_common(1)[0]
        best_bin_labeled_bp = sum(bin_by_reference_bp.get(best_bin, Counter()).values()) if best_bin else 0
        purity = best_bp / best_bin_labeled_bp if best_bin_labeled_bp else 0.0
        completeness = best_bp / truth_bp if truth_bp else 0.0
        metric_f1 = f1_score(purity, completeness)
        assigned_bp = assigned_reference_bp.get(genome_id, 0)
        reference_metrics.append(
            {
                "reference_id": genome_id,
                "organism_label": row["organism_label"],
                "phylum": row["phylum"],
                "role": row["role"],
                "reference_bp": truth_bp,
                "expected_genome_size": row["expected_genome_size"],
                "assigned_assembly_contigs": assigned_reference_contigs.get(genome_id, 0),
                "assigned_assembly_bp": assigned_bp,
                "assigned_assembly_bp_fraction": round(assigned_bp / truth_bp, 6) if truth_bp else 0.0,
                "detected_in_assembly": assigned_bp >= min_reference_assigned_bp,
                "best_bin_id": best_bin,
                "best_bin_bp_for_reference": best_bp,
                "best_bin_labeled_bp": best_bin_labeled_bp,
                "best_bin_purity": round(purity, 6),
                "best_bin_completeness_proxy": round(completeness, 6),
                "best_bin_f1_proxy": round(metric_f1, 6),
                "recovered_at_threshold": purity >= min_purity and completeness >= min_completeness,
                "high_completeness_at_threshold": purity >= min_purity and completeness >= high_completeness,
            }
        )

    total_assigned_truth_bp = sum(assigned_reference_bp.values())
    summary = {
        "references_total": len(reference_records),
        "references_detected_in_assembly": sum(1 for row in reference_metrics if row["detected_in_assembly"]),
        "references_with_bin_evidence": sum(1 for row in reference_metrics if row["best_bin_id"]),
        "references_recovered_at_threshold": sum(1 for row in reference_metrics if row["recovered_at_threshold"]),
        "references_high_completeness_at_threshold": sum(1 for row in reference_metrics if row["high_completeness_at_threshold"]),
        "assigned_reference_bp": total_assigned_truth_bp,
        "predicted_bins": len(bins),
        "bins_with_labels": sum(1 for row in bin_metrics if row["bp_assigned_labeled"]),
        "interpretable_bins": sum(1 for row in bin_metrics if row["interpretable"]),
        "recovered_bins_at_threshold": sum(1 for row in bin_metrics if row["recovered_at_threshold"]),
        "high_completeness_bins_at_threshold": sum(1 for row in bin_metrics if row["high_completeness_at_threshold"]),
        "binned_assigned_bp": binned_assigned_bp,
        "binned_unassigned_or_ambiguous_bp": binned_unassigned_or_ambiguous_bp,
        "best_bin_f1_proxy": max((float(row["f1_proxy"]) for row in bin_metrics), default=0.0),
        "best_bin_completeness_proxy": max((float(row["completeness_proxy"]) for row in bin_metrics), default=0.0),
        "best_bin_purity": max((float(row["purity"]) for row in bin_metrics), default=0.0),
    }
    return summary, bin_metrics, reference_metrics


def write_tsv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def write_assignments(path: Path, assignments: dict[str, dict[str, object]]) -> None:
    fields = [
        "contig_id",
        "status",
        "length",
        "aligned_bp",
        "best_reference_bp",
        "query_coverage",
        "reference_dominance",
        "genome_id",
        "organism_label",
        "phylum",
        "candidate_genome_id",
        "candidate_organism_label",
        "candidate_phylum",
    ]
    rows = [{"contig_id": contig_id, **row} for contig_id, row in sorted(assignments.items())]
    write_tsv(path, rows, fields)


def write_markdown(path: Path, report: dict[str, object], bin_metrics: list[dict[str, object]], reference_metrics: list[dict[str, object]]) -> None:
    summary = report["summary"]
    top_bins = sorted(bin_metrics, key=lambda row: (float(row["f1_proxy"]), float(row["completeness_proxy"])), reverse=True)[:10]
    top_refs = sorted(
        reference_metrics,
        key=lambda row: (float(row["best_bin_f1_proxy"]), float(row["assigned_assembly_bp_fraction"])),
        reverse=True,
    )[:10]
    lines = [
        "# MBARC26 Alignment-Based MAG Truth Scoring",
        "",
        f"Status: `{report['status']}`",
        "",
        f"Truth-score status: `{report['truth_score_status']}`",
        "",
        "## Scope",
        "",
        "This report aligns the MBARC26 assembly to 26 article-derived GenBank reference FASTAs and transfers reference labels to assembled contigs before scoring MetaBAT2 bins.",
        "",
        "It is a defined-community reference-alignment proxy. It is not CAMI/AMBER, CheckM, GTDB-Tk, BUSCO, CAT, or MIMAG quality output.",
        "",
        "## Alignment Transfer",
        "",
        f"- Query contigs: `{report['alignment_summary']['query_contigs']}`",
        f"- Aligned contigs: `{report['alignment_summary']['aligned_contigs']}`",
        f"- Assigned contigs: `{report['alignment_summary']['assigned_contigs']}`",
        f"- Assigned query bp fraction: `{report['alignment_summary']['assigned_query_bp_fraction']}`",
        f"- Minimum identity: `{report['thresholds']['min_identity']}`",
        f"- Minimum query coverage for label transfer: `{report['thresholds']['min_query_coverage']}`",
        f"- Minimum reference dominance: `{report['thresholds']['min_reference_dominance']}`",
        "",
        "## Reference Summary",
        "",
        f"- Expected references: `{summary['references_total']}`",
        f"- References detected in assembly: `{summary['references_detected_in_assembly']}`",
        f"- References with bin evidence: `{summary['references_with_bin_evidence']}`",
        f"- References recovered at threshold: `{summary['references_recovered_at_threshold']}`",
        "",
        "## Bin Summary",
        "",
        f"- Bins scored: `{summary['predicted_bins']}`",
        f"- Bins with transferred labels: `{summary['bins_with_labels']}`",
        f"- Interpretable bins: `{summary['interpretable_bins']}`",
        f"- Recovered bins at purity >= {report['thresholds']['min_purity']} and completeness >= {report['thresholds']['min_completeness']}: `{summary['recovered_bins_at_threshold']}`",
        f"- Best bin F1 proxy: `{summary['best_bin_f1_proxy']}`",
        "",
        "## Top Predicted Bins",
        "",
        "| Bin | Dominant reference | Organism | Purity | Completeness proxy | F1 proxy | Labeled bp |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in top_bins:
        lines.append(
            "| `{bin_id}` | `{dominant_reference_id}` | {dominant_organism_label} | {purity} | {completeness_proxy} | {f1_proxy} | {bp_assigned_labeled} |".format(
                **row
            )
        )
    lines.extend(
        [
            "",
            "## Top References",
            "",
            "| Reference | Organism | Best bin | Assigned assembly bp fraction | Best-bin purity | Best-bin completeness proxy |",
            "| --- | --- | --- | ---: | ---: | ---: |",
        ]
    )
    for row in top_refs:
        lines.append(
            "| `{reference_id}` | {organism_label} | `{best_bin_id}` | {assigned_assembly_bp_fraction} | {best_bin_purity} | {best_bin_completeness_proxy} |".format(
                **row
            )
        )
    lines.extend(
        [
            "",
            "## Outputs",
            "",
            f"- JSON: `{report['outputs']['json']}`",
            f"- Bin metrics: `{report['outputs']['bin_metrics']}`",
            f"- Reference metrics: `{report['outputs']['reference_metrics']}`",
            f"- Contig assignments: `{report['outputs']['contig_assignments']}`",
            "",
            "## Interpretation",
            "",
            "The result can support a bounded biological validation claim only as reference-alignment proxy scoring for a defined mock community.",
            "",
            "Report purity, completeness, and F1 fields with the `proxy` qualifier because they are derived from alignment-transferred labels and the downloaded Table-1 nucleotide references.",
            "",
            "## Limitations",
            "",
            "- MBARC26 does not provide a CAMI-format binning truth file in this workspace audit.",
            "- Some Table-1 genomes have multiple scaffolds, while the first-pass manifest records one GenBank nucleotide accession per organism.",
            "- Low-abundance organisms may assemble poorly and should not be interpreted as absent without read-level or coverage-aware review.",
            "- PacBio data are excluded from this first paired-end Illumina run.",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def update_registry(registry: Path, report: dict[str, object]) -> None:
    if not registry.exists():
        raise SystemExit(f"Registry does not exist: {registry}")
    with registry.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fieldnames = reader.fieldnames or []
        rows = list(reader)
    for row in rows:
        if row.get("candidate_id") != PROJECT_ID:
            continue
        row["status"] = report["status"]
        row["truth_set_or_claim"] = (
            "MBARC26 reference-alignment proxy scoring is available against the 26 article-derived GenBank nucleotide references; "
            "no CAMI-format truth file was used."
        )
        row["expected_outputs"] = (
            f"{report['summary']['references_detected_in_assembly']} of {report['summary']['references_total']} references detected in assembly; "
            f"{report['summary']['bins_with_labels']} bins have transferred labels; "
            f"{report['summary']['recovered_bins_at_threshold']} bins recovered at workspace proxy threshold."
        )
        row["selection_decision"] = (
            "Completed or scored as a defined-community MAG validation artifact with alignment-transfer proxy metrics; "
            "interpret weaker than CAMI truth-set scores."
        )
        row["next_action"] = (
            "Review MBARC26 proxy scoring before adding PacBio hybrid data or large MAG databases; keep CheckM/GTDB-Tk deferred unless needed."
        )
        row["notes"] = (
            "Scoring report: 08_reports/mag_biological_validation/"
            "mbarc26_mock_community_alignment_truth_scoring.md. "
            "Metrics are alignment-derived proxies, not official AMBER, CheckM, GTDB-Tk, BUSCO, CAT, or MIMAG output."
        )
    with registry.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    args.workdir.mkdir(parents=True, exist_ok=True)
    workspace_before = workspace_usage_gb(ROOT)
    projected_workspace = round(workspace_before + 5.0, 3)
    if workspace_before >= args.max_workspace_gb:
        raise SystemExit(f"Workspace is already {workspace_before} GB, at or above {args.max_workspace_gb} GB")
    if projected_workspace > args.max_projected_workspace_gb:
        raise SystemExit(
            f"Projected workspace after alignment scoring is {projected_workspace} GB, above {args.max_projected_workspace_gb} GB"
        )

    assembly = locate_assembly(args.result_dir)
    bin_paths = locate_bins(args.result_dir)
    manifest_rows = load_reference_manifest(args.reference_manifest)
    reference_fasta, reference_labels, reference_bp, reference_records = prepare_reference_fasta(
        manifest_rows, args.workdir, args.force
    )
    alignment = run_alignment(
        reference_fasta=reference_fasta,
        query_fasta=assembly,
        workdir=args.workdir,
        threads=args.threads,
        min_identity=args.min_identity,
        min_length=args.min_alignment_length,
        force=args.force,
        skip_alignment=args.skip_alignment,
    )
    query_lengths = read_fasta_lengths(Path(alignment["query_fasta"]))
    assignments, alignment_summary = parse_coords(
        Path(alignment["coords"]),
        reference_labels=reference_labels,
        query_lengths=query_lengths,
        min_query_coverage=args.min_query_coverage,
        min_reference_dominance=args.min_reference_dominance,
    )
    bins = load_bin_contigs(bin_paths)
    summary, bin_metrics, reference_metrics = score_bins(
        bins=bins,
        assignments=assignments,
        reference_bp=reference_bp,
        reference_records=reference_records,
        min_bin_labeled_bp=args.min_bin_labeled_bp,
        min_purity=args.min_purity,
        min_completeness=args.min_completeness,
        high_completeness=args.high_completeness,
        min_reference_assigned_bp=args.min_reference_assigned_bp,
    )

    truth_score_status = "PASS_WITH_LIMITATIONS"
    issues: list[str] = []
    if alignment_summary["assigned_contigs"] == 0:
        issues.append("No assembled contigs received confident MBARC26 reference labels")
    if summary["bins_with_labels"] == 0:
        issues.append("No MetaBAT2 bins contain contigs with transferred MBARC26 reference labels")
    if issues:
        truth_score_status = "FAIL"

    base = "mbarc26_mock_community_alignment_truth_scoring"
    json_path = args.outdir / f"{base}.json"
    md_path = args.outdir / f"{base}.md"
    bin_tsv = args.outdir / f"{base}_bins.tsv"
    reference_tsv = args.outdir / f"{base}_references.tsv"
    assignment_tsv = args.outdir / f"{base}_contig_assignments.tsv"
    report = {
        "status": truth_score_status,
        "truth_score_status": truth_score_status,
        "timestamp_utc": now_utc(),
        "project_id": PROJECT_ID,
        "scope": "Defined-community reference-alignment proxy scoring for MBARC26; not formal CAMI/AMBER or MAG database QC.",
        "inputs": {
            "result_dir": str(args.result_dir),
            "assembly": str(assembly),
            "reference_manifest": str(args.reference_manifest),
            "bin_count": len(bin_paths),
        },
        "alignment_outputs": alignment,
        "outputs": {
            "json": str(json_path),
            "markdown": str(md_path),
            "bin_metrics": str(bin_tsv),
            "reference_metrics": str(reference_tsv),
            "contig_assignments": str(assignment_tsv),
        },
        "thresholds": {
            "min_identity": args.min_identity,
            "min_alignment_length": args.min_alignment_length,
            "min_query_coverage": args.min_query_coverage,
            "min_reference_dominance": args.min_reference_dominance,
            "min_bin_labeled_bp": args.min_bin_labeled_bp,
            "min_purity": args.min_purity,
            "min_completeness": args.min_completeness,
            "high_completeness": args.high_completeness,
            "min_reference_assigned_bp": args.min_reference_assigned_bp,
        },
        "alignment_summary": alignment_summary,
        "summary": summary,
        "issues": issues,
        "limitations": [
            "Reference labels are transferred by assembly-to-reference alignment, not by a CAMI-format truth table.",
            "Metrics are proxy purity/completeness/recovery values and are not CheckM, GTDB-Tk, BUSCO, CAT, MIMAG, or official AMBER results.",
            "The first-pass MBARC26 run excludes optional PacBio data.",
        ],
        "workspace_gb_before": workspace_before,
        "workspace_gb_after": workspace_usage_gb(ROOT),
    }
    write_tsv(
        bin_tsv,
        bin_metrics,
        [
            "bin_id",
            "contigs_total",
            "bp_total",
            "bp_assigned_labeled",
            "bp_unassigned_or_ambiguous",
            "dominant_reference_id",
            "dominant_organism_label",
            "dominant_phylum",
            "dominant_reference_bp_in_bin",
            "reference_bp",
            "purity",
            "completeness_proxy",
            "contamination_proxy",
            "f1_proxy",
            "interpretable",
            "recovered_at_threshold",
            "high_completeness_at_threshold",
        ],
    )
    write_tsv(
        reference_tsv,
        reference_metrics,
        [
            "reference_id",
            "organism_label",
            "phylum",
            "role",
            "reference_bp",
            "expected_genome_size",
            "assigned_assembly_contigs",
            "assigned_assembly_bp",
            "assigned_assembly_bp_fraction",
            "detected_in_assembly",
            "best_bin_id",
            "best_bin_bp_for_reference",
            "best_bin_labeled_bp",
            "best_bin_purity",
            "best_bin_completeness_proxy",
            "best_bin_f1_proxy",
            "recovered_at_threshold",
            "high_completeness_at_threshold",
        ],
    )
    write_assignments(assignment_tsv, assignments)
    json_path.write_text(json.dumps({**report, "bin_metrics": bin_metrics, "reference_metrics": reference_metrics}, indent=2) + "\n")
    write_markdown(md_path, report, bin_metrics, reference_metrics)
    if args.update_registry:
        update_registry(args.registry, report)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Status: {truth_score_status}")
        print(f"Report: {md_path}")
    return 1 if truth_score_status == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())

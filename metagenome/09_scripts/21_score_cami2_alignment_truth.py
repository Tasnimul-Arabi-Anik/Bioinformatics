#!/usr/bin/env python3
"""Score CAMI2 MAG pilot bins by alignment-based truth label transfer."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = "cami2_toy_mouse_gut"
DEFAULT_RESULT_DIR = (
    ROOT
    / "07_results/_mag_biological_validation/cami2_toy_mouse_gut/mag/pilot_sample0_run_001"
)
DEFAULT_INPUT_DIR = ROOT / "07_results/_mag_biological_validation/cami2_toy_mouse_gut/input"
DEFAULT_OUTDIR = ROOT / "08_reports/mag_biological_validation"
DEFAULT_WORKDIR = (
    ROOT
    / "07_results/_mag_biological_validation/cami2_toy_mouse_gut/direct_truth_scoring/sample_0_alignment"
)
DEFAULT_REGISTRY = ROOT / "01_metadata/_mag_biological_validation/mag_candidate_registry.tsv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Align CAMI2 nf-core/mag pilot contigs to sample-0 GSA contigs, "
            "transfer genome labels, and score MetaBAT2 bins."
        )
    )
    parser.add_argument("--result-dir", type=Path, default=DEFAULT_RESULT_DIR, help="nf-core/mag pilot result directory.")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR, help="CAMI2 staged input/artifact directory.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--workdir", type=Path, default=DEFAULT_WORKDIR, help="Alignment work directory.")
    parser.add_argument("--sample-index", type=int, default=0, help="CAMI2 sample index, default: 0.")
    parser.add_argument("--threads", type=int, default=min(32, os.cpu_count() or 1), help="Threads for nucmer.")
    parser.add_argument("--min-identity", type=float, default=95.0, help="Minimum alignment identity for delta-filter.")
    parser.add_argument("--min-alignment-length", type=int, default=200, help="Minimum alignment length for delta-filter.")
    parser.add_argument("--min-query-coverage", type=float, default=0.80, help="Minimum query coverage by the best genome for a transferred label.")
    parser.add_argument("--min-genome-dominance", type=float, default=0.80, help="Minimum fraction of aligned query bp assigned to the best genome.")
    parser.add_argument("--max-workspace-gb", type=float, default=500.0, help="Hard workspace cap in GB.")
    parser.add_argument("--max-projected-workspace-gb", type=float, default=450.0, help="Refuse new alignment work above this projected GB use.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="MAG candidate registry TSV.")
    parser.add_argument("--force", action="store_true", help="Recreate prepared FASTA and alignment outputs.")
    parser.add_argument("--skip-alignment", action="store_true", help="Reuse an existing filtered coords file.")
    parser.add_argument("--update-registry", action="store_true", help="Update CAMI2 row in the MAG candidate registry.")
    parser.add_argument("--json", action="store_true", help="Print JSON summary to stdout.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def workspace_usage_gb(path: Path) -> float:
    result = subprocess.run(
        ["du", "-s", "-B1", str(path)],
        check=True,
        text=True,
        capture_output=True,
    )
    size = int(result.stdout.split()[0])
    return round(size / (1024**3), 3)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


def fasta_ids(path: Path) -> Iterable[str]:
    with open_text(path) as handle:
        for line in handle:
            if line.startswith(">"):
                yield line[1:].strip().split()[0]


def strip_fasta_suffix(path: Path) -> str:
    name = path.name
    for suffix in (".fa.gz", ".fasta.gz", ".fna.gz", ".fa", ".fasta", ".fna"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return path.stem


def locate_pilot_assembly(result_dir: Path) -> Path:
    candidates = sorted((result_dir / "Assembly").glob("**/*.contigs.fa.gz"))
    candidates += sorted((result_dir / "Assembly").glob("**/*.contigs.fasta.gz"))
    candidates += sorted((result_dir / "Assembly").glob("**/*.fa.gz"))
    if not candidates:
        raise SystemExit(f"No assembly FASTA found under {result_dir / 'Assembly'}")
    preferred = [path for path in candidates if "MEGAHIT" in str(path)]
    return preferred[0] if preferred else candidates[0]


def locate_bins(result_dir: Path) -> list[Path]:
    bins_dir = result_dir / "GenomeBinning/MetaBAT2/bins"
    candidates = sorted(bins_dir.glob("*.fa.gz")) + sorted(bins_dir.glob("*.fasta.gz"))
    if not candidates:
        raise SystemExit(f"No MetaBAT2 bin FASTA files found under {bins_dir}")
    return candidates


def locate_reference_fasta(input_dir: Path, sample_index: int) -> Path:
    sample_dir = input_dir / f"reference_contigs/sample_{sample_index}"
    candidates = sorted(sample_dir.glob("*anonymous_gsa.fasta.gz"))
    if candidates:
        return candidates[0]

    archive = locate_reference_archive(input_dir, sample_index)
    sample_dir.mkdir(parents=True, exist_ok=True)
    target = sample_dir / f"sample_{sample_index}__anonymous_gsa.fasta.gz"
    extract_tar_member(archive, "contigs/anonymous_gsa.fasta.gz", target)
    return target


def locate_reference_archive(input_dir: Path, sample_index: int) -> Path:
    archives = sorted((input_dir / "reference_contigs/archives").glob(f"*sample_{sample_index}_contigs.tar"))
    if not archives:
        raise SystemExit(
            "Missing sample reference-contigs archive. Run "
            "09_scripts/20_score_cami2_mag_truth.py --download-reference-contigs first."
        )
    return archives[0]


def extract_tar_member(archive: Path, suffix: str, target: Path) -> None:
    if target.exists():
        return
    with tarfile.open(archive, "r") as tar:
        for member in tar.getmembers():
            if member.name.endswith(suffix):
                source = tar.extractfile(member)
                if source is None:
                    break
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("wb") as out:
                    shutil.copyfileobj(source, out)
                return
    raise SystemExit(f"Could not find member ending {suffix!r} in {archive}")


def locate_or_extract_mapping(input_dir: Path, sample_index: int) -> Path:
    sample_dir = input_dir / f"reference_contigs/sample_{sample_index}"
    candidates = sorted(sample_dir.glob("*gsa_mapping_new.tsv.gz"))
    if candidates:
        return candidates[0]
    archive = locate_reference_archive(input_dir, sample_index)
    target = sample_dir / f"sample_{sample_index}__gsa_mapping_new.tsv.gz"
    extract_tar_member(archive, "contigs/gsa_mapping_new.tsv.gz", target)
    return target


def parse_gsa_mapping(path: Path) -> dict[str, dict[str, str]]:
    mapping: dict[str, dict[str, str]] = {}
    with gzip.open(path, "rt") as handle:
        for line in handle:
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.strip().split()
            if len(parts) < 3:
                continue
            mapping[parts[0]] = {"genome_id": parts[1], "tax_id": parts[2]}
    if not mapping:
        raise SystemExit(f"No reference labels parsed from {path}")
    return mapping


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
    ref_uncompressed = prepare_uncompressed(reference_fasta, workdir / "inputs/reference_gsa.fa", force)
    query_uncompressed = prepare_uncompressed(query_fasta, workdir / "inputs/pilot_megahit.fa", force)

    prefix = workdir / "pilot_vs_sample0_gsa"
    delta = Path(str(prefix) + ".delta")
    filtered = workdir / f"pilot_vs_sample0_gsa.i{min_identity:g}.l{min_length}.q.delta"
    coords = workdir / f"pilot_vs_sample0_gsa.i{min_identity:g}.l{min_length}.q.coords.tsv"

    if not shutil.which("nucmer"):
        raise SystemExit("nucmer is not available on PATH")
    if not shutil.which("delta-filter"):
        raise SystemExit("delta-filter is not available on PATH")
    if not shutil.which("show-coords"):
        raise SystemExit("show-coords is not available on PATH")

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
            nucmer_cmd.extend(["-p", str(prefix), str(ref_uncompressed), str(query_uncompressed)])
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
        "reference_fasta_uncompressed": str(ref_uncompressed),
        "query_fasta_uncompressed": str(query_uncompressed),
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
    min_genome_dominance: float,
) -> tuple[dict[str, dict[str, object]], dict[str, object]]:
    total_intervals: dict[str, list[tuple[int, int]]] = defaultdict(list)
    genome_intervals: dict[str, dict[str, list[tuple[int, int]]]] = defaultdict(lambda: defaultdict(list))
    genome_tax: dict[str, Counter[str]] = defaultdict(Counter)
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
            tax_id = label["tax_id"]
            interval = (min(q_start, q_end), max(q_start, q_end))
            total_intervals[query_id].append(interval)
            genome_intervals[query_id][genome_id].append(interval)
            genome_tax[genome_id][tax_id] += 1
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
                "best_genome_bp": 0,
                "query_coverage": 0.0,
                "genome_dominance": 0.0,
                "genome_id": "",
                "tax_id": "",
            }
            continue

        aligned_bp += total_bp
        best_genome = ""
        best_bp = 0
        for genome_id, intervals in genome_intervals[query_id].items():
            bp = merge_intervals(intervals)
            if bp > best_bp:
                best_genome = genome_id
                best_bp = bp

        query_coverage = best_bp / q_len if q_len else 0.0
        dominance = best_bp / total_bp if total_bp else 0.0
        confident = query_coverage >= min_query_coverage and dominance >= min_genome_dominance
        tax_id = genome_tax[best_genome].most_common(1)[0][0] if best_genome and genome_tax[best_genome] else ""
        status = "assigned" if confident else "ambiguous_or_partial"
        if confident:
            assigned += 1
            assigned_bp += q_len
        else:
            ambiguous += 1
        assignments[query_id] = {
            "status": status,
            "length": q_len,
            "aligned_bp": total_bp,
            "best_genome_bp": best_bp,
            "query_coverage": round(query_coverage, 4),
            "genome_dominance": round(dominance, 4),
            "genome_id": best_genome if confident else "",
            "tax_id": tax_id if confident else "",
            "candidate_genome_id": best_genome,
            "candidate_tax_id": tax_id,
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
    summary["aligned_query_bp_fraction"] = round(aligned_bp / summary["query_total_bp"], 4) if summary["query_total_bp"] else 0.0
    summary["assigned_query_bp_fraction"] = round(assigned_bp / summary["query_total_bp"], 4) if summary["query_total_bp"] else 0.0
    return assignments, summary


def load_bin_contigs(bin_paths: list[Path]) -> dict[str, dict[str, int]]:
    bins: dict[str, dict[str, int]] = {}
    for path in bin_paths:
        bin_id = strip_fasta_suffix(path)
        bins[bin_id] = read_fasta_lengths(path)
    return bins


def reference_genome_bp(reference_lengths: dict[str, int], reference_labels: dict[str, dict[str, str]]) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for contig_id, length in reference_lengths.items():
        label = reference_labels.get(contig_id)
        if label:
            totals[label["genome_id"]] += length
    return dict(totals)


def score_bins(
    bins: dict[str, dict[str, int]],
    assignments: dict[str, dict[str, object]],
    genome_reference_bp: dict[str, int],
) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for bin_id, contigs in sorted(bins.items()):
        genome_bp: Counter[str] = Counter()
        genome_tax: dict[str, Counter[str]] = defaultdict(Counter)
        total_bp = sum(contigs.values())
        labeled_bp = 0
        labeled_contigs = 0
        aligned_bp = 0
        for contig_id, length in contigs.items():
            assignment = assignments.get(contig_id, {})
            aligned_bp += int(assignment.get("aligned_bp", 0) or 0)
            if assignment.get("status") != "assigned":
                continue
            genome_id = str(assignment.get("genome_id", ""))
            tax_id = str(assignment.get("tax_id", ""))
            if not genome_id:
                continue
            genome_bp[genome_id] += length
            genome_tax[genome_id][tax_id] += length
            labeled_bp += length
            labeled_contigs += 1

        dominant_genome = ""
        dominant_bp = 0
        dominant_tax = ""
        if genome_bp:
            dominant_genome, dominant_bp = genome_bp.most_common(1)[0]
            if genome_tax[dominant_genome]:
                dominant_tax = genome_tax[dominant_genome].most_common(1)[0][0]

        purity_labeled = dominant_bp / labeled_bp if labeled_bp else 0.0
        purity_total = dominant_bp / total_bp if total_bp else 0.0
        reference_bp = genome_reference_bp.get(dominant_genome, 0)
        recovered_fraction = dominant_bp / reference_bp if reference_bp else 0.0
        records.append(
            {
                "bin_id": bin_id,
                "contigs": len(contigs),
                "total_bp": total_bp,
                "aligned_bp_evidence": aligned_bp,
                "labeled_contigs": labeled_contigs,
                "labeled_bp": labeled_bp,
                "labeled_bp_fraction": round(labeled_bp / total_bp, 4) if total_bp else 0.0,
                "dominant_genome_id": dominant_genome,
                "dominant_tax_id": dominant_tax,
                "dominant_genome_bp": dominant_bp,
                "purity_labeled_bp": round(purity_labeled, 4),
                "purity_total_bp": round(purity_total, 4),
                "non_dominant_labeled_fraction": round(1.0 - purity_labeled, 4) if labeled_bp else 0.0,
                "dominant_reference_bp": reference_bp,
                "dominant_genome_recovered_fraction_proxy": round(recovered_fraction, 4),
                "interpretable": bool(labeled_bp >= 100_000 and purity_labeled >= 0.8),
            }
        )
    return records


def write_tsv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def write_markdown(path: Path, summary: dict[str, object], bin_records: list[dict[str, object]]) -> None:
    top = sorted(
        bin_records,
        key=lambda row: (float(row["dominant_genome_recovered_fraction_proxy"]), int(row["dominant_genome_bp"])),
        reverse=True,
    )[:10]
    lines = [
        "# CAMI2 Sample 0 Alignment-Based MAG Truth Scoring",
        "",
        f"Status: `{summary['status']}`",
        "",
        f"Truth-score status: `{summary['truth_score_status']}`",
        "",
        "## Alignment Transfer",
        "",
        f"- Query contigs: `{summary['alignment_summary']['query_contigs']}`",
        f"- Aligned contigs: `{summary['alignment_summary']['aligned_contigs']}`",
        f"- Assigned contigs: `{summary['alignment_summary']['assigned_contigs']}`",
        f"- Assigned query bp fraction: `{summary['alignment_summary']['assigned_query_bp_fraction']}`",
        f"- Minimum identity: `{summary['thresholds']['min_identity']}`",
        f"- Minimum query coverage for label transfer: `{summary['thresholds']['min_query_coverage']}`",
        f"- Minimum genome dominance: `{summary['thresholds']['min_genome_dominance']}`",
        "",
        "## Bin Summary",
        "",
        f"- Bins scored: `{summary['bin_summary']['bins_scored']}`",
        f"- Bins with any transferred label: `{summary['bin_summary']['bins_with_labels']}`",
        f"- Interpretable bins: `{summary['bin_summary']['interpretable_bins']}`",
        f"- Bins with purity >= 0.90 and labeled bp >= 1 Mb: `{summary['bin_summary']['high_purity_1mb_bins']}`",
        f"- Best recovered-genome fraction proxy: `{summary['bin_summary']['best_recovered_fraction_proxy']}`",
        "",
        "## Top Bins",
        "",
        "| Bin | Labeled bp | Dominant genome | Purity labeled bp | Recovery proxy |",
        "| --- | ---: | --- | ---: | ---: |",
    ]
    for row in top:
        lines.append(
            "| `{bin_id}` | {labeled_bp} | `{dominant_genome_id}` | {purity_labeled_bp} | {dominant_genome_recovered_fraction_proxy} |".format(
                **row
            )
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "This is now direct alignment-based biological scoring against CAMI2 sample-0 GSA labels. "
            "It is more informative than exact-ID checks because it transfers genome labels from aligned reference contigs to the pilot MEGAHIT contigs.",
            "",
            "The reported purity and recovery values are proxies. They are not formal CAMI/AMBER scores and should not be reported as CheckM completeness or contamination.",
            "",
            "## Limitations",
            "",
            "- Labels are transferred from sample-0 GSA contigs, not from the pooled `PC...` gold-standard assembly.",
            "- Chimeric or weakly aligned contigs are marked unassigned by coverage and dominance thresholds.",
            "- The pilot used one CAMI2 sample and a deliberately bounded `nf-core/mag` configuration.",
            "- GTDB-Tk, CheckM, CheckM2, BUSCO, and CAT were intentionally deferred to avoid large database downloads before they are biologically justified.",
            "",
            "## Next Action",
            "",
            str(summary["next_action"]),
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def update_registry(registry: Path, summary: dict[str, object]) -> None:
    if not registry.exists():
        raise SystemExit(f"Registry not found: {registry}")
    with registry.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fieldnames = reader.fieldnames or []
        rows = list(reader)
    for row in rows:
        if row.get("candidate_id") == PROJECT_ID:
            row["status"] = "PASS_WITH_LIMITATIONS" if summary["status"] == "PASS_WITH_LIMITATIONS" else summary["status"]
            row["truth_set_or_claim"] = (
                "CAMI2 sample-0 alignment-based truth scoring is available. "
                "Purity and recovery are proxy metrics from GSA label transfer, not formal AMBER/CheckM scores."
            )
            row["expected_outputs"] = (
                f"Alignment labels assigned to {summary['alignment_summary']['assigned_contigs']} pilot contigs; "
                f"{summary['bin_summary']['bins_with_labels']} bins have transferred labels; "
                f"best recovery proxy={summary['bin_summary']['best_recovered_fraction_proxy']}."
            )
            row["selection_decision"] = (
                "Primary MAG biological-validation benchmark remains useful, with direct alignment-based proxy scoring now implemented."
            )
            row["next_action"] = summary["next_action"]
            row["notes"] = (
                "Alignment scoring report: 08_reports/mag_biological_validation/"
                "cami2_toy_mouse_gut_alignment_truth_scoring.md. "
                "Use proxy metrics cautiously; formal CAMI/AMBER scoring remains a possible follow-up."
            )
    with registry.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    args = parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    args.workdir.mkdir(parents=True, exist_ok=True)
    workspace_before = workspace_usage_gb(ROOT)
    if workspace_before >= args.max_workspace_gb:
        raise SystemExit(f"Workspace usage {workspace_before} GB is at or above cap {args.max_workspace_gb} GB")
    if workspace_before >= args.max_projected_workspace_gb and not args.skip_alignment:
        raise SystemExit(
            f"Workspace usage {workspace_before} GB is at or above projected-work stop gate "
            f"{args.max_projected_workspace_gb} GB"
        )

    pilot_assembly = locate_pilot_assembly(args.result_dir)
    bin_paths = locate_bins(args.result_dir)
    reference_fasta = locate_reference_fasta(args.input_dir, args.sample_index)
    mapping_path = locate_or_extract_mapping(args.input_dir, args.sample_index)
    reference_labels = parse_gsa_mapping(mapping_path)
    query_lengths = read_fasta_lengths(pilot_assembly)
    reference_lengths = read_fasta_lengths(reference_fasta)
    bins = load_bin_contigs(bin_paths)
    genome_reference_bp = reference_genome_bp(reference_lengths, reference_labels)

    alignment_paths = run_alignment(
        reference_fasta=reference_fasta,
        query_fasta=pilot_assembly,
        workdir=args.workdir,
        threads=args.threads,
        min_identity=args.min_identity,
        min_length=args.min_alignment_length,
        force=args.force,
        skip_alignment=args.skip_alignment,
    )

    assignments, alignment_summary = parse_coords(
        Path(alignment_paths["coords"]),
        reference_labels,
        query_lengths,
        args.min_query_coverage,
        args.min_genome_dominance,
    )
    bin_records = score_bins(bins, assignments, genome_reference_bp)
    bins_with_labels = sum(1 for row in bin_records if int(row["labeled_bp"]) > 0)
    interpretable_bins = sum(1 for row in bin_records if row["interpretable"])
    high_purity_1mb = sum(
        1
        for row in bin_records
        if float(row["purity_labeled_bp"]) >= 0.90 and int(row["labeled_bp"]) >= 1_000_000
    )
    best_recovered = max((float(row["dominant_genome_recovered_fraction_proxy"]) for row in bin_records), default=0.0)

    if alignment_summary["assigned_contigs"] and bins_with_labels:
        status = "PASS_WITH_LIMITATIONS"
        truth_score_status = "ALIGNMENT_LABEL_TRANSFER_COMPLETE"
        next_action = (
            "Review the alignment-scored bins and, if the proxy metrics are biologically useful for the question, "
            "scale cautiously beyond sample 0 or add formal CAMI/AMBER scoring before making publication-grade MAG claims."
        )
    elif alignment_summary["aligned_contigs"]:
        status = "BLOCKED"
        truth_score_status = "ALIGNMENTS_FOUND_NO_CONFIDENT_BIN_LABELS"
        next_action = "Relax thresholds only with justification, or inspect alignments for chimerism/fragmentation before scaling."
    else:
        status = "FAIL"
        truth_score_status = "NO_USABLE_ALIGNMENTS"
        next_action = "Investigate reference FASTA, pilot assembly, and nucmer logs before any further MAG validation."

    summary: dict[str, object] = {
        "status": status,
        "truth_score_status": truth_score_status,
        "timestamp_utc": now_utc(),
        "project_id": PROJECT_ID,
        "sample_index": args.sample_index,
        "result_dir": str(args.result_dir),
        "input_dir": str(args.input_dir),
        "workdir": str(args.workdir),
        "workspace_gb_before": workspace_before,
        "pilot_assembly": str(pilot_assembly),
        "pilot_assembly_sha256_uncompressed": sha256(pilot_assembly),
        "reference_fasta": str(reference_fasta),
        "reference_fasta_sha256_uncompressed": sha256(reference_fasta),
        "mapping_file": str(mapping_path),
        "mapping_file_sha256_uncompressed": sha256(mapping_path),
        "alignment_paths": alignment_paths,
        "thresholds": {
            "min_identity": args.min_identity,
            "min_alignment_length": args.min_alignment_length,
            "min_query_coverage": args.min_query_coverage,
            "min_genome_dominance": args.min_genome_dominance,
        },
        "alignment_summary": alignment_summary,
        "bin_summary": {
            "bins_scored": len(bin_records),
            "bins_with_labels": bins_with_labels,
            "interpretable_bins": interpretable_bins,
            "high_purity_1mb_bins": high_purity_1mb,
            "best_recovered_fraction_proxy": round(best_recovered, 4),
        },
        "next_action": next_action,
    }
    summary["workspace_gb_after"] = workspace_usage_gb(ROOT)

    json_path = args.outdir / "cami2_toy_mouse_gut_alignment_truth_scoring.json"
    md_path = args.outdir / "cami2_toy_mouse_gut_alignment_truth_scoring.md"
    bins_tsv = args.outdir / "cami2_toy_mouse_gut_alignment_truth_scoring_bins.tsv"
    assignments_tsv = args.outdir / "cami2_toy_mouse_gut_alignment_truth_scoring_contig_assignments.tsv"

    json_path.write_text(json.dumps({**summary, "bin_records": bin_records}, indent=2) + "\n")
    write_markdown(md_path, summary, bin_records)
    bin_fields = [
        "bin_id",
        "contigs",
        "total_bp",
        "aligned_bp_evidence",
        "labeled_contigs",
        "labeled_bp",
        "labeled_bp_fraction",
        "dominant_genome_id",
        "dominant_tax_id",
        "dominant_genome_bp",
        "purity_labeled_bp",
        "purity_total_bp",
        "non_dominant_labeled_fraction",
        "dominant_reference_bp",
        "dominant_genome_recovered_fraction_proxy",
        "interpretable",
    ]
    write_tsv(bins_tsv, bin_records, bin_fields)
    assignment_rows = [{"contig_id": key, **value} for key, value in sorted(assignments.items())]
    assignment_fields = [
        "contig_id",
        "status",
        "length",
        "aligned_bp",
        "best_genome_bp",
        "query_coverage",
        "genome_dominance",
        "genome_id",
        "tax_id",
        "candidate_genome_id",
        "candidate_tax_id",
    ]
    write_tsv(assignments_tsv, assignment_rows, assignment_fields)

    if args.update_registry:
        update_registry(args.registry, summary)

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"Status: {status}")
        print(f"Report: {md_path}")
        print(f"JSON: {json_path}")


if __name__ == "__main__":
    main()

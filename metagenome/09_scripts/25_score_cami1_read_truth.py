#!/usr/bin/env python3
"""Score CAMI1 MAG bins by transferring read-level CAMI truth labels to contigs."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RESULT_DIR = ROOT / "07_results" / "_mag_biological_validation" / "cami1_low_complexity" / "mag" / "run_001"
DEFAULT_READ_MAPPING = ROOT / "07_results" / "_mag_biological_validation" / "cami1_low_complexity" / "input" / "artifacts" / "gs_read_mapping.binning.gz"
DEFAULT_OUTDIR = ROOT / "08_reports" / "mag_biological_validation"
FASTA_SUFFIXES = (".fa", ".fasta", ".fna", ".fa.gz", ".fasta.gz", ".fna.gz")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Transfer CAMI1 read truth labels to assembly contigs and score bins.")
    parser.add_argument("--result-dir", type=Path, default=DEFAULT_RESULT_DIR, help="Completed nf-core/mag result directory.")
    parser.add_argument("--read-mapping", type=Path, default=DEFAULT_READ_MAPPING, help="CAMI read-to-genome binning truth file.")
    parser.add_argument("--bam", type=Path, required=True, help="BAM of CAMI reads mapped to assembled contigs.")
    parser.add_argument("--assembly", type=Path, default=None, help="Assembly FASTA. Defaults to the first MEGAHIT contig FASTA in result-dir.")
    parser.add_argument("--contig-to-bin", type=Path, default=None, help="nf-core/mag contig_to_bin_map.tsv. Defaults under result-dir.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--id", default="cami1_low_complexity", help="Report identifier.")
    parser.add_argument("--min-contig-reads", type=int, default=3, help="Minimum labeled read observations to assign a contig.")
    parser.add_argument("--min-contig-fraction", type=float, default=0.80, help="Minimum majority truth fraction to assign a contig.")
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    return parser.parse_args()


def open_text(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", errors="replace")
    return path.open(errors="replace")


def is_fasta(path: Path) -> bool:
    return path.name.lower().endswith(FASTA_SUFFIXES)


def require_file(path: Path, label: str) -> Path:
    if not path.exists() or not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f"ERROR: missing non-empty {label}: {path}")
    return path


def find_assembly(result_dir: Path) -> Path:
    candidates = sorted(path for path in (result_dir / "Assembly").rglob("*contigs*.fa*") if is_fasta(path) and path.stat().st_size > 0)
    if not candidates:
        raise SystemExit(f"ERROR: no assembly contig FASTA found under {result_dir / 'Assembly'}")
    return candidates[0]


def read_fasta_lengths(path: Path) -> dict[str, int]:
    lengths: dict[str, int] = {}
    current: str | None = None
    size = 0
    with open_text(path) as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if current is not None:
                    lengths[current] = size
                current = line[1:].split()[0]
                size = 0
            else:
                size += len(line)
    if current is not None:
        lengths[current] = size
    return lengths


def read_contig_to_bin(path: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        required = {"contig_id", "bin_id"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"ERROR: contig-to-bin map missing columns {sorted(missing)}: {path}")
        for row in reader:
            contig = row.get("contig_id", "")
            bin_id = row.get("bin_id", "")
            if contig and bin_id:
                mapping[contig] = bin_id
    return mapping


def normalize_read_id(read_id: str) -> str:
    if read_id.endswith("/1") or read_id.endswith("/2"):
        return read_id[:-2]
    return read_id


def read_cami_truth(path: Path) -> tuple[dict[str, tuple[str, str]], Counter[str], dict[str, str]]:
    labels: dict[str, tuple[str, str]] = {}
    truth_read_counts: Counter[str] = Counter()
    taxid_by_bin: dict[str, str] = {}
    with open_text(path) as handle:
        for line in handle:
            line = line.rstrip("\n")
            if not line or line.startswith("@"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            read_id, truth_bin, taxid = parts[0], parts[1], parts[2]
            if not read_id or not truth_bin:
                continue
            labels[read_id] = (truth_bin, taxid)
            truth_read_counts[truth_bin] += 1
            taxid_by_bin.setdefault(truth_bin, taxid)
    if not labels:
        raise SystemExit(f"ERROR: no CAMI truth read labels parsed from {path}")
    return labels, truth_read_counts, taxid_by_bin


def stream_bam_truth_counts(bam: Path, truth_labels: dict[str, tuple[str, str]]) -> tuple[dict[str, Counter[str]], Counter[str], dict[str, str], dict[str, int]]:
    cmd = ["samtools", "view", "-F", "260", str(bam)]
    contig_truth: dict[str, Counter[str]] = defaultdict(Counter)
    truth_taxid: dict[str, str] = {}
    stats = {"alignment_records": 0, "truth_labeled_records": 0, "truth_unlabeled_records": 0}
    truth_observations: Counter[str] = Counter()
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    except FileNotFoundError as exc:
        raise SystemExit("ERROR: samtools not found; cannot stream BAM alignments") from exc

    assert proc.stdout is not None
    for line in proc.stdout:
        if not line:
            continue
        stats["alignment_records"] += 1
        parts = line.split("\t", 4)
        if len(parts) < 3:
            continue
        read_id = normalize_read_id(parts[0])
        contig = parts[2]
        label = truth_labels.get(read_id)
        if label is None:
            stats["truth_unlabeled_records"] += 1
            continue
        truth_bin, taxid = label
        contig_truth[contig][truth_bin] += 1
        truth_observations[truth_bin] += 1
        truth_taxid.setdefault(truth_bin, taxid)
        stats["truth_labeled_records"] += 1
        if stats["alignment_records"] % 10_000_000 == 0:
            print(f"processed {stats['alignment_records']} BAM alignment records", file=sys.stderr)

    stderr = proc.stderr.read() if proc.stderr is not None else ""
    rc = proc.wait()
    if rc != 0:
        raise SystemExit(f"ERROR: samtools view failed with exit {rc}: {stderr.strip()}")
    return contig_truth, truth_observations, truth_taxid, stats


def n50(lengths: Iterable[int]) -> int:
    vals = sorted((value for value in lengths if value > 0), reverse=True)
    total = sum(vals)
    if total == 0:
        return 0
    threshold = total / 2
    running = 0
    for value in vals:
        running += value
        if running >= threshold:
            return value
    return 0


def write_tsv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main() -> int:
    args = parse_args()
    result_dir = args.result_dir.resolve()
    read_mapping = require_file(args.read_mapping.resolve(), "CAMI read mapping")
    bam = require_file(args.bam.resolve(), "assembly-read BAM")
    assembly = require_file((args.assembly or find_assembly(result_dir)).resolve(), "assembly FASTA")
    contig_to_bin_path = require_file((args.contig_to_bin or (result_dir / "GenomeBinning" / "contig_to_bin" / "contig_to_bin_map.tsv")).resolve(), "contig-to-bin map")

    args.outdir.mkdir(parents=True, exist_ok=True)
    safe_id = "".join(char if char.isalnum() or char in {"-", "_", "."} else "_" for char in args.id)

    contig_lengths = read_fasta_lengths(assembly)
    contig_to_bin = read_contig_to_bin(contig_to_bin_path)
    truth_labels, truth_read_counts, taxid_by_truth = read_cami_truth(read_mapping)
    contig_truth, truth_observations, observed_taxid_by_truth, bam_stats = stream_bam_truth_counts(bam, truth_labels)
    taxid_by_truth.update(observed_taxid_by_truth)

    contig_rows: list[dict[str, object]] = []
    truth_assigned_bp: Counter[str] = Counter()
    contig_assignment: dict[str, tuple[str, str, int, int, float]] = {}
    for contig, length in sorted(contig_lengths.items()):
        counter = contig_truth.get(contig, Counter())
        total_reads = sum(counter.values())
        top_truth = ""
        top_taxid = ""
        top_reads = 0
        top_fraction = 0.0
        assigned_truth = ""
        if total_reads:
            top_truth, top_reads = counter.most_common(1)[0]
            top_taxid = taxid_by_truth.get(top_truth, "")
            top_fraction = top_reads / total_reads
            if top_reads >= args.min_contig_reads and top_fraction >= args.min_contig_fraction:
                assigned_truth = top_truth
                truth_assigned_bp[assigned_truth] += length
                contig_assignment[contig] = (assigned_truth, top_taxid, length, total_reads, top_fraction)
        contig_rows.append(
            {
                "contig_id": contig,
                "length_bp": length,
                "truth_labeled_read_observations": total_reads,
                "top_truth_bin": top_truth,
                "top_taxid": top_taxid,
                "top_truth_reads": top_reads,
                "top_truth_fraction": round(top_fraction, 6),
                "assigned_truth_bin": assigned_truth,
                "predicted_bin": contig_to_bin.get(contig, ""),
            }
        )

    bin_truth_bp: dict[str, Counter[str]] = defaultdict(Counter)
    bin_bp: Counter[str] = Counter()
    bin_contigs: Counter[str] = Counter()
    for contig, bin_id in contig_to_bin.items():
        length = contig_lengths.get(contig, 0)
        bin_bp[bin_id] += length
        bin_contigs[bin_id] += 1
        assigned = contig_assignment.get(contig)
        if assigned:
            truth_bin = assigned[0]
            bin_truth_bp[bin_id][truth_bin] += length

    bin_rows: list[dict[str, object]] = []
    for bin_id in sorted(bin_bp):
        counter = bin_truth_bp.get(bin_id, Counter())
        assigned_bp = sum(counter.values())
        top_truth = ""
        top_taxid = ""
        top_bp = 0
        purity = 0.0
        recovery = 0.0
        if assigned_bp:
            top_truth, top_bp = counter.most_common(1)[0]
            top_taxid = taxid_by_truth.get(top_truth, "")
            purity = top_bp / assigned_bp
            recovery = top_bp / truth_assigned_bp[top_truth] if truth_assigned_bp[top_truth] else 0.0
        bin_rows.append(
            {
                "bin_id": bin_id,
                "contigs": bin_contigs[bin_id],
                "total_bp": bin_bp[bin_id],
                "assigned_truth_bp": assigned_bp,
                "top_truth_bin": top_truth,
                "top_taxid": top_taxid,
                "top_truth_bp": top_bp,
                "purity_bp": round(purity, 6),
                "recovery_bp_proxy": round(recovery, 6),
            }
        )

    assigned_bp_total = sum(truth_assigned_bp.values())
    assembly_bp = sum(contig_lengths.values())
    bins_with_truth = [row for row in bin_rows if row["assigned_truth_bp"]]
    high_purity_bins = [row for row in bins_with_truth if float(row["purity_bp"]) >= 0.90]
    high_purity_1mb_bins = [row for row in high_purity_bins if int(row["assigned_truth_bp"]) >= 1_000_000]
    weighted_purity = 0.0
    if bins_with_truth:
        denom = sum(int(row["assigned_truth_bp"]) for row in bins_with_truth)
        weighted_purity = sum(float(row["purity_bp"]) * int(row["assigned_truth_bp"]) for row in bins_with_truth) / denom if denom else 0.0

    summary = {
        "status": "PASS_WITH_LIMITATIONS" if bins_with_truth and assigned_bp_total else "FAIL",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "id": args.id,
        "method": "CAMI1 read-label transfer to assembled contigs by majority aligned read truth label",
        "result_dir": str(result_dir),
        "assembly": str(assembly),
        "bam": str(bam),
        "read_mapping": str(read_mapping),
        "contig_to_bin": str(contig_to_bin_path),
        "min_contig_reads": args.min_contig_reads,
        "min_contig_fraction": args.min_contig_fraction,
        "assembly_contigs": len(contig_lengths),
        "assembly_bp": assembly_bp,
        "assembly_n50": n50(contig_lengths.values()),
        "bam_stats": bam_stats,
        "truth_read_ids": len(truth_labels),
        "truth_bins_in_read_map": len(truth_read_counts),
        "truth_bins_observed_in_bam": len(truth_observations),
        "contigs_with_truth_reads": sum(1 for row in contig_rows if int(row["truth_labeled_read_observations"]) > 0),
        "assigned_contigs": len(contig_assignment),
        "assigned_bp": assigned_bp_total,
        "assigned_bp_fraction": round(assigned_bp_total / assembly_bp, 6) if assembly_bp else 0.0,
        "predicted_bins": len(bin_rows),
        "bins_with_assigned_truth": len(bins_with_truth),
        "bins_purity_ge_0_90": len(high_purity_bins),
        "bins_purity_ge_0_90_and_assigned_bp_ge_1mb": len(high_purity_1mb_bins),
        "weighted_purity_bp": round(weighted_purity, 6),
        "top_bins": sorted(bin_rows, key=lambda row: int(row["assigned_truth_bp"]), reverse=True)[:20],
        "limitations": [
            "Read-label transfer is a workspace proxy, not official CAMI AMBER output.",
            "Contigs are assigned to a truth genome only when the majority aligned read label passes the configured read-count and fraction thresholds.",
            "Recovery is measured against assembled bp assigned by this proxy, not against complete source-genome length.",
            "GTDB-Tk, BUSCO, CheckM, CheckM2, CAT, and ALE were not used for this CAMI1 run.",
        ],
    }

    contig_path = args.outdir / f"{safe_id}_read_truth_contig_assignments.tsv"
    bin_path = args.outdir / f"{safe_id}_read_truth_bin_metrics.tsv"
    json_path = args.outdir / f"{safe_id}_read_truth_summary.json"
    md_path = args.outdir / f"{safe_id}_read_truth_summary.md"
    write_tsv(
        contig_path,
        contig_rows,
        [
            "contig_id",
            "length_bp",
            "truth_labeled_read_observations",
            "top_truth_bin",
            "top_taxid",
            "top_truth_reads",
            "top_truth_fraction",
            "assigned_truth_bin",
            "predicted_bin",
        ],
    )
    write_tsv(
        bin_path,
        bin_rows,
        [
            "bin_id",
            "contigs",
            "total_bp",
            "assigned_truth_bp",
            "top_truth_bin",
            "top_taxid",
            "top_truth_bp",
            "purity_bp",
            "recovery_bp_proxy",
        ],
    )
    json_path.write_text(json.dumps(summary, indent=2) + "\n")
    with md_path.open("w") as handle:
        handle.write(f"# CAMI1 Read-Truth MAG Scoring: `{args.id}`\n\n")
        handle.write(f"Status: `{summary['status']}`\n\n")
        handle.write(f"Method: {summary['method']}\n\n")
        handle.write("## Summary\n\n")
        for key in [
            "assembly_contigs",
            "assembly_bp",
            "assembly_n50",
            "contigs_with_truth_reads",
            "assigned_contigs",
            "assigned_bp",
            "assigned_bp_fraction",
            "predicted_bins",
            "bins_with_assigned_truth",
            "bins_purity_ge_0_90",
            "bins_purity_ge_0_90_and_assigned_bp_ge_1mb",
            "weighted_purity_bp",
        ]:
            handle.write(f"- {key}: `{summary[key]}`\n")
        handle.write("\n## Top Bins\n\n")
        handle.write("| bin_id | assigned_truth_bp | top_truth_bin | purity_bp | recovery_bp_proxy |\n")
        handle.write("| --- | ---: | --- | ---: | ---: |\n")
        for row in summary["top_bins"][:10]:
            handle.write(
                f"| {row['bin_id']} | {row['assigned_truth_bp']} | {row['top_truth_bin']} | {row['purity_bp']} | {row['recovery_bp_proxy']} |\n"
            )
        handle.write("\n## Outputs\n\n")
        handle.write(f"- Contig assignments: `{contig_path}`\n")
        handle.write(f"- Bin metrics: `{bin_path}`\n")
        handle.write(f"- JSON summary: `{json_path}`\n")
        handle.write("\n## Limitations\n\n")
        for limitation in summary["limitations"]:
            handle.write(f"- {limitation}\n")

    if args.json:
        print(json.dumps(summary, indent=2))
    return 0 if summary["status"] != "FAIL" else 1


if __name__ == "__main__":
    raise SystemExit(main())

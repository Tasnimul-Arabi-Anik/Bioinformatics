#!/usr/bin/env python3
"""Score the CAMI2 mouse-gut nf-core/mag pilot against available truth artifacts.

The current pilot assembly creates MEGAHIT contig IDs, while the staged CAMI
gold-standard binnings use gold-standard pooled-assembly IDs. This script
therefore refuses to report direct bin precision/recall unless contig IDs
overlap. It still records valid assembly/bin summaries, truth-artifact context,
and a concrete next action for true biological scoring.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import shutil
import statistics
import sys
import tarfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = "cami2_toy_mouse_gut"
DEFAULT_INPUT_DIR = ROOT / "07_results" / "_mag_biological_validation" / PROJECT_ID / "input"
DEFAULT_RESULT_DIR = ROOT / "07_results" / "_mag_biological_validation" / PROJECT_ID / "mag" / "pilot_sample0_run_001"
DEFAULT_OUTDIR = ROOT / "08_reports" / "mag_biological_validation"
REGISTRY = ROOT / "01_metadata" / "_mag_biological_validation" / "mag_candidate_registry.tsv"
FRL_DATASET = "https://frl.publisso.de/data/frl:6421672/dataset"
USER_AGENT = "metagenome-workspace-cami2-truth-scoring/1.0"
FASTA_SUFFIXES = (".fa", ".fasta", ".fna", ".fa.gz", ".fasta.gz", ".fna.gz")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Score CAMI2 nf-core/mag pilot outputs against staged truth artifacts.")
    parser.add_argument("--result-dir", type=Path, default=DEFAULT_RESULT_DIR, help="nf-core/mag pilot result directory.")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR, help="CAMI2 staged input/artifact directory.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--sample-index", type=int, default=0, help="CAMI2 sample index used by the pilot.")
    parser.add_argument("--download-reference-contigs", action="store_true", help="Download the small FRL sample contigs archive if missing.")
    parser.add_argument("--update-registry", action="store_true", help="Update CAMI2 row in the MAG validation registry.")
    parser.add_argument("--force", action="store_true", help="Overwrite generated extracted reference FASTA if present.")
    parser.add_argument("--max-workspace-gb", type=float, default=500.0, help="Hard workspace cap in GB.")
    parser.add_argument("--max-projected-workspace-gb", type=float, default=450.0, help="Refuse downloads above this projected GB use.")
    parser.add_argument("--json", action="store_true", help="Print JSON summary to stdout.")
    return parser.parse_args()


def workspace_usage_gb(path: Path) -> float:
    total = 0
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [name for name in dirnames if name not in {".git"}]
        for filename in filenames:
            file_path = Path(dirpath) / filename
            try:
                total += file_path.lstat().st_size
            except OSError:
                continue
    return round(total / (1024**3), 3)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def open_text(path: Path):
    if path.name.endswith(".gz"):
        return gzip.open(path, "rt", errors="replace")
    return path.open(errors="replace")


def is_fasta(path: Path) -> bool:
    return path.name.lower().endswith(FASTA_SUFFIXES)


def fasta_stats(path: Path) -> dict[str, object]:
    lengths: list[int] = []
    current = 0
    with open_text(path) as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if current:
                    lengths.append(current)
                current = 0
            else:
                current += len(line)
    if current:
        lengths.append(current)
    return {
        "path": str(path),
        "records": len(lengths),
        "total_bp": sum(lengths),
        "max_bp": max(lengths) if lengths else 0,
        "n50": n50(lengths),
        "sha256": sha256(path),
    }


def fasta_ids(path: Path) -> set[str]:
    ids: set[str] = set()
    with open_text(path) as handle:
        for line in handle:
            if line.startswith(">"):
                ids.add(line[1:].strip().split()[0])
    return ids


def n50(lengths: list[int]) -> int:
    ordered = sorted((length for length in lengths if length > 0), reverse=True)
    total = sum(ordered)
    if not total:
        return 0
    half = total / 2
    running = 0
    for length in ordered:
        running += length
        if running >= half:
            return length
    return 0


def find_one(patterns: list[str], base: Path) -> Path | None:
    for pattern in patterns:
        matches = sorted(base.glob(pattern))
        if matches:
            return matches[0]
    return None


def find_assembly(result_dir: Path) -> Path | None:
    return find_one(["Assembly/MEGAHIT/*.contigs.fa.gz", "Assembly/**/*.fa.gz", "**/*contigs*.fa.gz"], result_dir)


def find_bin_fastas(result_dir: Path) -> list[Path]:
    base = result_dir / "GenomeBinning" / "MetaBAT2" / "bins"
    if not base.exists():
        return []
    return sorted(path for path in base.glob("*.fa.gz") if path.is_file() and path.stat().st_size > 0)


def read_contig_to_bin(path: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for row in reader:
            contig_id = row.get("contig_id", "")
            bin_id = row.get("bin_id", "")
            if contig_id and bin_id:
                mapping[contig_id] = bin_id
    return mapping


def parse_cami_binning(path: Path) -> dict[str, dict[str, str]]:
    rows: dict[str, dict[str, str]] = {}
    header: list[str] | None = None
    with path.open(errors="replace") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            if line.startswith("@@"):
                header = line[2:].split("\t")
                continue
            if line.startswith("@"):
                continue
            if header is None:
                continue
            values = line.split("\t")
            record = {key: values[index] if index < len(values) else "" for index, key in enumerate(header)}
            seqid = record.get("SEQUENCEID", "")
            if seqid:
                rows[seqid] = record
    return rows


def summarize_cami_truth(path: Path) -> dict[str, object]:
    records = parse_cami_binning(path)
    bin_ids = {record.get("BINID", "") for record in records.values() if record.get("BINID", "")}
    taxids = {record.get("TAXID", "") for record in records.values() if record.get("TAXID", "")}
    total_length = 0
    length_count = 0
    for record in records.values():
        length = record.get("LENGTH", "")
        if length:
            try:
                total_length += int(float(length))
                length_count += 1
            except ValueError:
                pass
    return {
        "path": str(path),
        "records": len(records),
        "bin_count": len(bin_ids),
        "taxid_count": len(taxids),
        "total_length_bp": total_length,
        "records_with_length": length_count,
        "sha256": sha256(path),
    }


def summarize_coverage(path: Path) -> dict[str, object]:
    values: list[float] = []
    with path.open(errors="replace") as handle:
        for line in handle:
            if line.startswith("@") or not line.strip():
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 2:
                continue
            try:
                values.append(float(parts[1]))
            except ValueError:
                continue
    return {
        "path": str(path),
        "genome_count": len(values),
        "min_coverage": min(values) if values else 0,
        "median_coverage": statistics.median(values) if values else 0,
        "max_coverage": max(values) if values else 0,
        "genomes_ge_1x": sum(1 for value in values if value >= 1),
        "genomes_ge_5x": sum(1 for value in values if value >= 5),
        "genomes_ge_10x": sum(1 for value in values if value >= 10),
        "sha256": sha256(path),
    }


def head_size(url: str) -> int:
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:
        length = response.headers.get("Content-Length")
        if not length:
            raise RuntimeError(f"Missing Content-Length for {url}")
        return int(length)


def download_file(url: str, destination: Path, expected_bytes: int, force: bool) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not force:
        if destination.stat().st_size != expected_bytes:
            raise RuntimeError(f"Existing file has wrong size: {destination}")
        return
    tmp = destination.with_suffix(destination.suffix + ".part")
    if force and tmp.exists():
        tmp.unlink()
    existing = tmp.stat().st_size if tmp.exists() else 0
    headers = {"User-Agent": USER_AGENT}
    if existing:
        headers["Range"] = f"bytes={existing}-"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=180) as response:
        status = getattr(response, "status", response.getcode())
        mode = "ab" if existing and status == 206 else "wb"
        with tmp.open(mode) as handle:
            while True:
                chunk = response.read(4 * 1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
    if tmp.stat().st_size != expected_bytes:
        raise RuntimeError(f"Downloaded file has wrong size: {tmp}")
    tmp.replace(destination)


def safe_member_name(name: str) -> str:
    return name.replace("/", "__").replace("\\", "__").replace("..", "_")


def extract_reference_fastas(archive: Path, outdir: Path, force: bool) -> list[Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    with tarfile.open(archive, "r") as tar:
        members = [member for member in tar.getmembers() if member.isfile() and member.name.lower().endswith(FASTA_SUFFIXES)]
        for member in members:
            destination = outdir / safe_member_name(member.name)
            if destination.exists() and not force:
                extracted.append(destination)
                continue
            source = tar.extractfile(member)
            if source is None:
                continue
            tmp = destination.with_suffix(destination.suffix + ".part")
            with source, tmp.open("wb") as handle:
                shutil.copyfileobj(source, handle, length=4 * 1024 * 1024)
            tmp.replace(destination)
            extracted.append(destination)
    return sorted(extracted)


def maybe_stage_reference_contigs(args: argparse.Namespace, summary: dict[str, object]) -> list[Path]:
    archive_dir = args.input_dir / "reference_contigs" / "archives"
    fasta_dir = args.input_dir / "reference_contigs" / f"sample_{args.sample_index}"
    archive = archive_dir / f"2017.12.29_11.37.26_sample_{args.sample_index}_contigs.tar"
    url = f"{FRL_DATASET}/2017.12.29_11.37.26_sample_{args.sample_index}_contigs.tar"
    existing_fastas = sorted(path for path in fasta_dir.glob("*") if path.is_file() and is_fasta(path))
    if existing_fastas and not args.force:
        return existing_fastas
    if not archive.exists() and not args.download_reference_contigs:
        summary["reference_contigs_status"] = "MISSING_NOT_DOWNLOADED"
        summary["reference_contigs_url"] = url
        return []
    if not archive.exists() or args.force:
        expected = head_size(url)
        workspace_before = workspace_usage_gb(ROOT)
        projected = round(workspace_before + (expected * 2) / (1024**3), 3)
        if workspace_before >= args.max_workspace_gb:
            raise SystemExit(f"Workspace is already {workspace_before} GB, at or above {args.max_workspace_gb} GB")
        if projected > args.max_projected_workspace_gb:
            raise SystemExit(f"Projected workspace use {projected} GB exceeds {args.max_projected_workspace_gb} GB")
        download_file(url, archive, expected, args.force)
        summary["reference_contigs_downloaded"] = True
        summary["reference_contigs_archive_bytes"] = expected
        summary["reference_contigs_archive_sha256"] = sha256(archive)
        summary["reference_contigs_url"] = url
    fastas = extract_reference_fastas(archive, fasta_dir, args.force)
    summary["reference_contigs_status"] = "PRESENT" if fastas else "NO_FASTA_IN_ARCHIVE"
    summary["reference_contigs_archive"] = str(archive)
    return fastas


def write_tsv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def update_registry(result: dict[str, object]) -> None:
    if not REGISTRY.exists():
        return
    with REGISTRY.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fields = reader.fieldnames or []
        rows = [dict(row) for row in reader]
    for row in rows:
        if row.get("candidate_id") != PROJECT_ID:
            continue
        row["status"] = "PASS_WITH_LIMITATIONS"
        row["expected_outputs"] = (
            "PASS_WITH_LIMITATIONS: pilot produced non-empty assembly/bins and CAMI truth context was scored; "
            "direct bin precision/recall is blocked because pilot MEGAHIT contig IDs do not match CAMI gold-standard pooled-assembly PC IDs."
        )
        row["next_action"] = (
            "For direct truth scoring, align pilot contigs to the CAMI gold-standard assembly or run a binning-only workflow on the "
            "gold-standard assembly so contig IDs match the CAMI truth binnings."
        )
        row["notes"] = (
            "Truth scoring report: 08_reports/mag_biological_validation/cami2_toy_mouse_gut_truth_scoring.md. "
            f"Direct contig-ID overlap={result.get('direct_id_overlap_count', 0)}; "
            f"assembly/reference ratio={result.get('pilot_vs_reference_assembly_bp_ratio', 'NA')}."
        )
    tmp = REGISTRY.with_suffix(REGISTRY.suffix + ".tmp")
    with tmp.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(REGISTRY)


def main() -> int:
    args = parse_args()
    args.input_dir = args.input_dir.resolve()
    args.result_dir = args.result_dir.resolve()
    args.outdir = args.outdir.resolve()
    args.outdir.mkdir(parents=True, exist_ok=True)

    summary: dict[str, object] = {
        "status": "PASS_WITH_LIMITATIONS",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project_id": PROJECT_ID,
        "sample_index": args.sample_index,
        "result_dir": str(args.result_dir),
        "input_dir": str(args.input_dir),
        "workspace_gb_before": workspace_usage_gb(ROOT),
    }
    issues: list[str] = []
    limitations: list[str] = []

    assembly = find_assembly(args.result_dir)
    if assembly is None:
        issues.append("pilot MEGAHIT assembly FASTA not found")
        assembly_stats = {}
        pilot_ids: set[str] = set()
    else:
        assembly_stats = fasta_stats(assembly)
        pilot_ids = fasta_ids(assembly)
    bins = find_bin_fastas(args.result_dir)
    bin_stats = [fasta_stats(path) for path in bins]
    contig_to_bin_path = args.result_dir / "GenomeBinning" / "contig_to_bin" / "contig_to_bin_map.tsv"
    contig_to_bin = read_contig_to_bin(contig_to_bin_path) if contig_to_bin_path.exists() else {}

    truth_path = args.input_dir / "benchmark_artifacts" / "3632511" / "cami2_mouse_gut_gsa_pooled.binning"
    metabat_reference_path = args.input_dir / "benchmark_artifacts" / "3629590" / "cami2_mouse_gut_metabat2.12.1.binning"
    maxbin_reference_path = args.input_dir / "benchmark_artifacts" / "3629588" / "cami2_mouse_gut_maxbin2.2.7.binning"
    coverage_path = args.input_dir / "benchmark_artifacts" / "3667475" / "cami2_mouse_gut_average_genome_coverage.tsv"

    truth_records = parse_cami_binning(truth_path) if truth_path.exists() else {}
    direct_overlap = sorted(set(contig_to_bin) & set(truth_records))
    truth_summary = summarize_cami_truth(truth_path) if truth_path.exists() else {"path": str(truth_path), "missing": True}
    metabat_reference_summary = summarize_cami_truth(metabat_reference_path) if metabat_reference_path.exists() else {"path": str(metabat_reference_path), "missing": True}
    maxbin_reference_summary = summarize_cami_truth(maxbin_reference_path) if maxbin_reference_path.exists() else {"path": str(maxbin_reference_path), "missing": True}
    coverage_summary = summarize_coverage(coverage_path) if coverage_path.exists() else {"path": str(coverage_path), "missing": True}

    reference_fastas = maybe_stage_reference_contigs(args, summary)
    reference_stats = [fasta_stats(path) for path in reference_fastas]
    reference_stats_sorted = sorted(reference_stats, key=lambda item: int(item["total_bp"]), reverse=True)
    primary_reference = reference_stats_sorted[0] if reference_stats_sorted else {}

    if not direct_overlap:
        truth_score_status = "BLOCKED_DIRECT_CONTIG_ID_MISMATCH"
        limitations.append(
            "Direct bin precision/recall is not reported because pilot contigs use MEGAHIT k141 IDs while CAMI truth binnings use PC IDs from the gold-standard pooled assembly."
        )
    else:
        truth_score_status = "DIRECT_ID_OVERLAP_AVAILABLE"
        limitations.append("Direct ID overlap exists; only simple overlap counts are currently reported.")

    assembly_bp = int(assembly_stats.get("total_bp", 0) or 0)
    reference_bp = int(primary_reference.get("total_bp", 0) or 0)
    ratio = round(assembly_bp / reference_bp, 4) if reference_bp else None
    if reference_bp:
        limitations.append(
            "Reference contig comparison is an assembly-size/contiguity proxy, not a genome-aware bin accuracy score."
        )
    else:
        limitations.append("Per-sample reference contigs were not available, so assembly-size proxy scoring is limited.")

    if issues:
        status = "FAIL"
    else:
        status = "PASS_WITH_LIMITATIONS"

    result = {
        **summary,
        "status": status,
        "truth_score_status": truth_score_status,
        "direct_id_overlap_count": len(direct_overlap),
        "pilot_contig_count": len(pilot_ids),
        "pilot_binned_contig_count": len(contig_to_bin),
        "truth_contig_count": len(truth_records),
        "pilot_assembly": assembly_stats,
        "pilot_bins": {
            "file_count": len(bin_stats),
            "total_bp": sum(int(item["total_bp"]) for item in bin_stats),
            "records": sum(int(item["records"]) for item in bin_stats),
            "largest_bin_bp": max((int(item["total_bp"]) for item in bin_stats), default=0),
            "bins": bin_stats,
        },
        "cami_truth": truth_summary,
        "cami_reference_metabat2_on_gsa": metabat_reference_summary,
        "cami_reference_maxbin2_on_gsa": maxbin_reference_summary,
        "cami_average_genome_coverage": coverage_summary,
        "reference_contig_fastas": reference_stats_sorted,
        "primary_reference_contigs": primary_reference,
        "pilot_vs_reference_assembly_bp_ratio": ratio,
        "issues": issues,
        "limitations": limitations,
        "next_action": (
            "For direct biological bin scoring, align pilot contigs to a CAMI gold-standard assembly and transfer truth labels, "
            "or run binning against the gold-standard assembly so contig IDs match the staged CAMI truth binnings."
        ),
        "workspace_gb_after": workspace_usage_gb(ROOT),
    }

    safe_id = "cami2_toy_mouse_gut_truth_scoring"
    json_path = args.outdir / f"{safe_id}.json"
    md_path = args.outdir / f"{safe_id}.md"
    bin_tsv = args.outdir / f"{safe_id}_pilot_bins.tsv"
    json_path.write_text(json.dumps(result, indent=2) + "\n")
    write_tsv(
        bin_tsv,
        bin_stats,
        ["path", "records", "total_bp", "max_bp", "n50", "sha256"],
    )
    with md_path.open("w") as handle:
        handle.write("# CAMI2 Toy Mouse-Gut Truth Scoring\n\n")
        handle.write(f"Status: `{result['status']}`\n\n")
        handle.write(f"Truth-score status: `{truth_score_status}`\n\n")
        handle.write(f"Direct contig-ID overlap: `{len(direct_overlap)}`\n\n")
        handle.write("## Pilot Outputs\n\n")
        handle.write(f"- Assembly bp: `{assembly_stats.get('total_bp', 0)}`\n")
        handle.write(f"- Assembly N50: `{assembly_stats.get('n50', 0)}`\n")
        handle.write(f"- Bins: `{len(bin_stats)}`\n")
        handle.write(f"- Binned bp: `{result['pilot_bins']['total_bp']}`\n")
        handle.write("\n## CAMI Truth Context\n\n")
        handle.write(f"- Gold-standard pooled binning contigs: `{truth_summary.get('records', 0)}`\n")
        handle.write(f"- Gold-standard genome/bin IDs: `{truth_summary.get('bin_count', 0)}`\n")
        handle.write(f"- Average-coverage genomes: `{coverage_summary.get('genome_count', 0)}`\n")
        handle.write(f"- Reference MetaBAT2-on-GSA bins: `{metabat_reference_summary.get('bin_count', 0)}`\n")
        handle.write("\n## Reference Assembly Proxy\n\n")
        if primary_reference:
            handle.write(f"- Reference FASTA: `{primary_reference.get('path')}`\n")
            handle.write(f"- Reference bp: `{primary_reference.get('total_bp')}`\n")
            handle.write(f"- Pilot/reference bp ratio: `{ratio}`\n")
        else:
            handle.write("No per-sample reference FASTA was available for proxy comparison.\n")
        handle.write("\n## Interpretation\n\n")
        handle.write(
            "The pilot is biologically meaningful as a real CAMI2 MAG-route execution, but direct bin accuracy is not yet measurable from the staged truth files because contig IDs do not match. "
            "Do not report precision, recall, completeness, or contamination from this truth set until contigs are aligned to a gold-standard assembly or the workflow is run on a matching assembly.\n\n"
        )
        handle.write("## Limitations\n\n")
        for limitation in limitations:
            handle.write(f"- {limitation}\n")
        handle.write("\n## Next Action\n\n")
        handle.write(result["next_action"] + "\n")

    if args.update_registry:
        update_registry(result)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Status: {result['status']}")
        print(f"Truth-score status: {truth_score_status}")
        print(f"Report: {md_path}")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())

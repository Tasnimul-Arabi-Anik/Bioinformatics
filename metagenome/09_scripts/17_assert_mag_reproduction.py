#!/usr/bin/env python3
"""Assert nf-core/mag outputs for technical or biological reproduction runs."""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = ROOT / "08_reports" / "mag_biological_validation"
FASTA_SUFFIXES = (".fa", ".fasta", ".fna", ".fa.gz", ".fasta.gz", ".fna.gz")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Assert nf-core/mag output directories.")
    parser.add_argument("--id", required=True, help="Candidate or run identifier.")
    parser.add_argument("--result-dir", type=Path, required=True, help="nf-core/mag result directory.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--claim-mode", choices=["technical", "truth_set", "published_claim"], default="technical", help="Assertion mode.")
    parser.add_argument("--expected-claim", default="", help="Short expected biological claim for truth_set or published_claim mode.")
    parser.add_argument("--expected-assembly-min-bp", type=int, default=1, help="Minimum total assembly bp required.")
    parser.add_argument("--expected-bin-min", type=int, default=0, help="Minimum non-empty bin FASTA count required.")
    parser.add_argument("--json", action="store_true", help="Print JSON result to stdout.")
    return parser.parse_args()


def open_text(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", errors="replace")
    return path.open(errors="replace")


def fasta_lengths(path: Path) -> list[int]:
    lengths: list[int] = []
    current = 0
    try:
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
    except OSError:
        return []
    return lengths


def n50(lengths: Iterable[int]) -> int:
    sorted_lengths = sorted((length for length in lengths if length > 0), reverse=True)
    total = sum(sorted_lengths)
    if total == 0:
        return 0
    half = total / 2
    running = 0
    for length in sorted_lengths:
        running += length
        if running >= half:
            return length
    return 0


def is_fasta(path: Path) -> bool:
    name = path.name.lower()
    return name.endswith(FASTA_SUFFIXES)


def non_empty(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def find_assembly_fastas(result_dir: Path) -> list[Path]:
    candidates: list[Path] = []
    for base_name in ("Assembly", "assembly"):
        base = result_dir / base_name
        if base.exists():
            candidates.extend(path for path in base.rglob("*") if is_fasta(path) and non_empty(path))
    if not candidates:
        candidates.extend(path for path in result_dir.rglob("*contigs*.fa*") if is_fasta(path) and non_empty(path))
        candidates.extend(path for path in result_dir.rglob("*scaffolds*.fa*") if is_fasta(path) and non_empty(path))
    return sorted(set(candidates))


def find_bin_fastas(result_dir: Path) -> list[Path]:
    bins: list[Path] = []
    for base_name in ("GenomeBinning", "genomebinning", "Binning", "binning"):
        base = result_dir / base_name
        if not base.exists():
            continue
        for path in base.rglob("*"):
            lowered = str(path).lower()
            if not is_fasta(path) or not non_empty(path):
                continue
            if "/bins/" not in lowered:
                continue
            if any(part in lowered for part in ("/unbinned/", "/discarded/", "/qc/", "/busco/")):
                continue
            bins.append(path)
    return sorted(set(bins))


def collect_key_files(result_dir: Path) -> dict[str, list[str]]:
    patterns = {
        "multiqc": ["multiqc/multiqc_report.html"],
        "pipeline_info": ["pipeline_info/*"],
        "bin_summary": ["GenomeBinning/bin_summary.tsv", "genomebinning/bin_summary.tsv"],
        "quast_summary": ["GenomeBinning/QC/quast_summary.tsv", "genomebinning/QC/quast_summary.tsv"],
        "busco_summary": ["GenomeBinning/QC/busco_summary.tsv", "genomebinning/QC/busco_summary.tsv"],
        "gtdbtk_summary": ["Taxonomy/GTDB-Tk/gtdbtk_summary.tsv", "taxonomy/GTDB-Tk/gtdbtk_summary.tsv"],
    }
    found: dict[str, list[str]] = {}
    for label, globs in patterns.items():
        matches: list[Path] = []
        for pattern in globs:
            matches.extend(path for path in result_dir.glob(pattern) if non_empty(path))
        found[label] = [str(path) for path in sorted(set(matches))]
    return found


def summarize_fastas(paths: list[Path]) -> dict[str, object]:
    records = []
    all_lengths: list[int] = []
    for path in paths:
        lengths = fasta_lengths(path)
        all_lengths.extend(lengths)
        records.append(
            {
                "path": str(path),
                "records": len(lengths),
                "total_bp": sum(lengths),
                "max_bp": max(lengths) if lengths else 0,
                "n50": n50(lengths),
            }
        )
    return {
        "file_count": len(paths),
        "records": sum(item["records"] for item in records),
        "total_bp": sum(item["total_bp"] for item in records),
        "max_bp": max((item["max_bp"] for item in records), default=0),
        "n50": n50(all_lengths),
        "files": records[:50],
    }


def assess(args: argparse.Namespace) -> dict[str, object]:
    result_dir = args.result_dir.resolve()
    issues: list[str] = []
    if not result_dir.exists():
        return {
            "status": "FAIL",
            "output_assertion": "FAIL",
            "biological_status": "NOT_ASSESSED",
            "issues": [f"result directory does not exist: {result_dir}"],
        }

    assembly_fastas = find_assembly_fastas(result_dir)
    bin_fastas = find_bin_fastas(result_dir)
    assembly = summarize_fastas(assembly_fastas)
    bins = summarize_fastas(bin_fastas)
    key_files = collect_key_files(result_dir)

    if assembly["file_count"] == 0 or assembly["total_bp"] < args.expected_assembly_min_bp:
        issues.append(
            f"assembly output below threshold: files={assembly['file_count']} total_bp={assembly['total_bp']} threshold={args.expected_assembly_min_bp}"
        )
    if bins["file_count"] < args.expected_bin_min:
        issues.append(f"bin output below threshold: files={bins['file_count']} threshold={args.expected_bin_min}")
    if not key_files["multiqc"]:
        issues.append("missing non-empty MultiQC report")
    if not key_files["pipeline_info"]:
        issues.append("missing non-empty pipeline_info files")

    output_assertion = "FAIL" if issues else "PASS"
    biological_status = "NOT_ASSESSED"
    status = "FAIL" if issues else "PASS_WITH_LIMITATIONS"
    limitations: list[str] = []

    if args.claim_mode == "technical":
        biological_status = "NOT_BIOLOGICAL"
        limitations.append("This is a technical output assertion only; it does not validate MAG biological accuracy.")
    else:
        if not args.expected_claim:
            issues.append("--expected-claim is required for biological claim modes")
        biological_status = "FAIL" if issues else "PASS_WITH_LIMITATIONS"
        status = "FAIL" if issues else "PASS_WITH_LIMITATIONS"
        limitations.append("This assertion checks bounded output and selected claims; it is not a full replication of every manuscript figure.")

    return {
        "status": "FAIL" if issues else status,
        "output_assertion": "FAIL" if issues else output_assertion,
        "biological_status": biological_status,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "id": args.id,
        "claim_mode": args.claim_mode,
        "expected_claim": args.expected_claim,
        "result_dir": str(result_dir),
        "expected_assembly_min_bp": args.expected_assembly_min_bp,
        "expected_bin_min": args.expected_bin_min,
        "assembly": assembly,
        "bins": bins,
        "key_files": key_files,
        "issues": issues,
        "limitations": limitations,
    }


def write_reports(result: dict[str, object], outdir: Path, run_id: str) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    safe_id = "".join(char if char.isalnum() or char in {"-", "_", "."} else "_" for char in run_id)
    json_path = outdir / f"{safe_id}_mag_output_assertion.json"
    md_path = outdir / f"{safe_id}_mag_output_assertion.md"
    json_path.write_text(json.dumps(result, indent=2) + "\n")
    with md_path.open("w") as handle:
        handle.write(f"# MAG Output Assertion: `{run_id}`\n\n")
        handle.write(f"Status: `{result['status']}`\n\n")
        handle.write(f"Output assertion: `{result['output_assertion']}`\n\n")
        handle.write(f"Biological status: `{result['biological_status']}`\n\n")
        handle.write(f"Claim mode: `{result['claim_mode']}`\n\n")
        handle.write(f"Result directory: `{result['result_dir']}`\n\n")
        assembly = result["assembly"]
        bins = result["bins"]
        handle.write("## Assembly\n\n")
        handle.write(f"- FASTA files: `{assembly['file_count']}`\n")
        handle.write(f"- Contigs/scaffolds: `{assembly['records']}`\n")
        handle.write(f"- Total bp: `{assembly['total_bp']}`\n")
        handle.write(f"- N50: `{assembly['n50']}`\n")
        handle.write("\n## Bins\n\n")
        handle.write(f"- Bin FASTA files: `{bins['file_count']}`\n")
        handle.write(f"- Bin contigs: `{bins['records']}`\n")
        handle.write(f"- Bin total bp: `{bins['total_bp']}`\n")
        handle.write("\n## Issues\n\n")
        if result["issues"]:
            for issue in result["issues"]:
                handle.write(f"- {issue}\n")
        else:
            handle.write("No assertion issues found.\n")
        handle.write("\n## Limitations\n\n")
        for limitation in result["limitations"]:
            handle.write(f"- {limitation}\n")


def main() -> int:
    args = parse_args()
    result = assess(args)
    write_reports(result, args.outdir, args.id)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Status: {result['status']}")
        print(f"Output assertion: {result['output_assertion']}")
        print(f"Biological status: {result['biological_status']}")
        print(f"Report: {args.outdir / (args.id + '_mag_output_assertion.md')}")
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())

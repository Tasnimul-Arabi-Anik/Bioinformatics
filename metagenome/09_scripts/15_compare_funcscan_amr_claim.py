#!/usr/bin/env python3
"""Compare funcscan AMR output against bounded AMR manuscript claims."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create an AMR claim-check report from nf-core/funcscan AMRFinderPlus or ABRicate output."
    )
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument("--amrfinder-tsv", type=Path, help="AMRFinderPlus TSV from nf-core/funcscan.")
    input_group.add_argument("--abricate-tsv", type=Path, help="ABRicate TSV/TXT report from nf-core/funcscan.")
    parser.add_argument("--outdir", required=True, type=Path, help="Output report directory.")
    parser.add_argument("--project", required=True, help="Project/publication identifier.")
    parser.add_argument("--paper-title", required=True, help="Paper title.")
    parser.add_argument("--doi", required=True, help="Paper DOI.")
    parser.add_argument("--accession", required=True, help="Input sequence accession.")
    parser.add_argument("--pipeline-version", required=True, help="nf-core/funcscan version used.")
    parser.add_argument("--database", required=True, help="Database version/path used.")
    parser.add_argument(
        "--expected-gene",
        action="append",
        default=[],
        help="Expected AMR gene symbol. May be repeated. mcr-1 matches mcr-1.1.",
    )
    parser.add_argument(
        "--expected-absent-gene",
        action="append",
        default=[],
        help="AMR gene symbol expected to be absent. May be repeated.",
    )
    parser.add_argument(
        "--expected-class",
        action="append",
        default=[],
        help="Expected AMR class, e.g. COLISTIN. May be repeated.",
    )
    parser.add_argument("--allow-no-hits", action="store_true", help="Allow a header-only AMR report when checking absence claims.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing output files.")
    return parser.parse_args()


def require_file(path: Path) -> None:
    if not path.exists():
        raise SystemExit(f"ERROR: Missing AMR TSV/report: {path}")
    if path.stat().st_size == 0:
        raise SystemExit(f"ERROR: Empty AMR TSV/report: {path}")


def normalized(value: str) -> str:
    return (value or "").strip().lower()


def gene_matches(expected: str, observed: str) -> bool:
    exp = normalized(expected)
    obs = normalized(observed)
    return obs == exp or obs.startswith(exp + ".") or obs.startswith(exp + "_")


def read_hits(path: Path, allow_no_hits: bool) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if not reader.fieldnames:
            raise SystemExit("ERROR: AMR TSV/report has no header")
        rows = [dict(row) for row in reader]
    if not rows and not allow_no_hits:
        raise SystemExit("ERROR: AMR TSV/report has no hits")
    return rows


def input_path(args: argparse.Namespace) -> Path:
    return args.abricate_tsv if args.abricate_tsv else args.amrfinder_tsv


def tool_label(args: argparse.Namespace) -> str:
    return "abricate" if args.abricate_tsv else "amrfinderplus"


def get(row: dict[str, str], *names: str) -> str:
    for name in names:
        if name in row:
            return row.get(name, "")
    return ""


def write_tsv(path: Path, rows: list[dict[str, str]], fields: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()
    amr_tsv = input_path(args)
    tool = tool_label(args)
    require_file(amr_tsv)
    if args.outdir.exists() and any(args.outdir.iterdir()) and not args.force:
        raise SystemExit(f"ERROR: Output directory is not empty; use --force: {args.outdir}")
    args.outdir.mkdir(parents=True, exist_ok=True)

    hits = read_hits(amr_tsv, args.allow_no_hits)
    observed_genes = [get(row, "Element symbol", "gene_symbol", "Gene symbol", "GENE") for row in hits]
    observed_classes = [get(row, "Class", "class", "RESISTANCE") for row in hits]

    checks: list[dict[str, str]] = []
    for expected in args.expected_gene:
        matched_rows = [row for row in hits if gene_matches(expected, get(row, "Element symbol", "gene_symbol", "Gene symbol", "GENE"))]
        if matched_rows:
            best = matched_rows[0]
            observed = get(best, "Element symbol", "gene_symbol", "Gene symbol", "GENE")
            identity = get(best, "% Identity to reference", "%IDENTITY")
            coverage = get(best, "% Coverage of reference", "%COVERAGE")
            amr_class = get(best, "Class", "class", "RESISTANCE")
            details = (
                f"{observed}; identity={identity}; "
                f"coverage={coverage}; class={amr_class}"
            )
            status = "MATCH"
        else:
            details = "not detected"
            status = "MISMATCH"
        checks.append(
            {
                "claim_type": "amr_gene_detected",
                "feature": expected,
                "expected": "detected",
                "observed": details,
                "status": status,
            }
        )

    for expected in args.expected_absent_gene:
        matched_rows = [row for row in hits if gene_matches(expected, get(row, "Element symbol", "gene_symbol", "Gene symbol", "GENE"))]
        if matched_rows:
            best = matched_rows[0]
            observed = get(best, "Element symbol", "gene_symbol", "Gene symbol", "GENE")
            identity = get(best, "% Identity to reference", "%IDENTITY")
            coverage = get(best, "% Coverage of reference", "%COVERAGE")
            amr_class = get(best, "Class", "class", "RESISTANCE")
            details = (
                f"{observed}; identity={identity}; "
                f"coverage={coverage}; class={amr_class}"
            )
            status = "MISMATCH"
        else:
            details = "not detected"
            status = "MATCH"
        checks.append(
            {
                "claim_type": "amr_gene_absent",
                "feature": expected,
                "expected": "absent",
                "observed": details,
                "status": status,
            }
        )

    for expected in args.expected_class:
        exp = normalized(expected)
        matches = []
        for value in observed_classes:
            split_values = [part.strip() for part in value.replace(",", ";").split(";") if part.strip()]
            if any(normalized(part) == exp for part in split_values):
                matches.append(value)
        checks.append(
            {
                "claim_type": "amr_class_detected",
                "feature": expected,
                "expected": "detected",
                "observed": ",".join(sorted(set(matches))) if matches else "not detected",
                "status": "MATCH" if matches else "MISMATCH",
            }
        )

    if not checks:
        raise SystemExit("ERROR: Provide at least one --expected-gene, --expected-absent-gene, or --expected-class")

    status_counts = Counter(row["status"] for row in checks)
    status = "PASS_WITH_LIMITATIONS" if status_counts.get("MISMATCH", 0) == 0 else "FAIL"

    fields = ["claim_type", "feature", "expected", "observed", "status"]
    write_tsv(args.outdir / "claim_checks.tsv", checks, fields)

    summary = {
        "project": args.project,
        "paper_title": args.paper_title,
        "doi": args.doi,
        "accession": args.accession,
        "pipeline": "nf-core/funcscan",
        "pipeline_version": args.pipeline_version,
        "tool": tool,
        "database": args.database,
        "amr_tsv": str(amr_tsv),
        "amrfinder_tsv": str(amr_tsv) if tool == "amrfinderplus" else "",
        "abricate_tsv": str(amr_tsv) if tool == "abricate" else "",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": status,
        "claim_status_counts": dict(status_counts),
        "hit_count": len(hits),
        "allow_no_hits": args.allow_no_hits,
        "observed_genes": sorted(set(filter(None, observed_genes))),
        "observed_classes": sorted(set(filter(None, observed_classes))),
        "limitations": [
            f"This checks {tool} detection in a supplied sequence file, not phenotype or expression.",
            "Gene symbols may include allele suffixes; expected-gene matching treats suffixes such as mcr-1.1 as compatible with mcr-1, while exact allele expectations such as blaKPC-2 remain explicit.",
            "A single plasmid/genome/metagenome assembly check validates only the selected bounded AMR signal, not environmental complexity or MAG recovery.",
        ],
    }
    if tool == "abricate":
        summary["limitations"].append(
            "ABRicate database release date and scope must be reported separately; database choice can change gene names, resistance class labels, and hit counts."
        )
    (args.outdir / "comparison_summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    with (args.outdir / "comparison_summary.md").open("w") as handle:
        handle.write(f"# {args.project} AMR Claim Check\n\n")
        handle.write(f"Status: `{status}`\n\n")
        handle.write(f"Paper: {args.paper_title}\n\n")
        handle.write(f"DOI: `{args.doi}`\n\n")
        handle.write(f"Accession: `{args.accession}`\n\n")
        handle.write("## Claim Checks\n\n")
        handle.write("| Claim type | Feature | Expected | Observed | Status |\n")
        handle.write("| --- | --- | --- | --- | --- |\n")
        for row in checks:
            handle.write(
                f"| {row['claim_type']} | `{row['feature']}` | {row['expected']} | {row['observed']} | `{row['status']}` |\n"
            )
        handle.write(f"\n## Observed {tool} Hits\n\n")
        if hits:
            for row in hits:
                gene = get(row, "Element symbol", "gene_symbol", "Gene symbol", "GENE") or "unknown"
                cls = get(row, "Class", "class", "RESISTANCE") or "unknown"
                ident = get(row, "% Identity to reference", "%IDENTITY") or "NA"
                cov = get(row, "% Coverage of reference", "%COVERAGE") or "NA"
                handle.write(f"- `{gene}` ({cls}), identity `{ident}`, coverage `{cov}`\n")
        else:
            handle.write("No AMR hits were present in the input report.\n")
        handle.write("\n## Limitations\n\n")
        for limitation in summary["limitations"]:
            handle.write(f"- {limitation}\n")

    print(json.dumps({"status": status, "claim_status_counts": dict(status_counts)}, indent=2))
    return 0 if status != "FAIL" else 1


if __name__ == "__main__":
    raise SystemExit(main())

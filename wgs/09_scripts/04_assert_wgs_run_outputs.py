#!/usr/bin/env python3
"""Assert that a WGS route produced non-empty outputs and provenance."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--route",
        required=True,
        choices=["bactopia", "bactopia_snippy", "bacass", "bactmap", "generic"],
        help="Route name.",
    )
    parser.add_argument("--result-dir", type=Path, required=True, help="Pipeline result directory.")
    parser.add_argument("--min-files", type=int, default=1, help="Minimum non-empty files expected.")
    parser.add_argument("--json-output", type=Path, help="Write assertion JSON.")
    parser.add_argument("--json", action="store_true", help="Print JSON to stdout.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def nonempty_files(path: Path) -> list[Path]:
    return [p for p in path.rglob("*") if p.is_file() and p.stat().st_size > 0]


def add_bactopia_snippy_checks(result_dir: Path, checks: list[dict[str, object]]) -> dict[str, object]:
    snippy_dirs = sorted(
        {
            p.parent
            for p in result_dir.glob("*/tools/snippy/*/*.vcf.gz")
            if p.is_file() and p.stat().st_size > 0
        }
    )
    aligned_fastas = sorted(p for p in result_dir.glob("*/tools/snippy/*/*.aligned.fa.gz") if p.is_file() and p.stat().st_size > 0)
    filtered_vcfs = sorted(p for p in result_dir.glob("*/tools/snippy/*/*.filt.vcf.gz") if p.is_file() and p.stat().st_size > 0)
    sample_names = sorted({p.parts[-4] for p in snippy_dirs if len(p.parts) >= 4})

    core_aln = sorted(result_dir.glob("bactopia-runs/snippy*/snippy-core/core-snp.aln.gz"))
    core_vcf = sorted(result_dir.glob("bactopia-runs/snippy*/snippy-core/core-snp.vcf.gz"))
    distance_tsv = sorted(result_dir.glob("bactopia-runs/snippy*/core-snp.distance.tsv"))
    tree_files = sorted(result_dir.glob("bactopia-runs/snippy*/**/*treefile")) + sorted(
        result_dir.glob("bactopia-runs/snippy*/**/*.tre")
    )
    iqtree_logs = sorted(result_dir.glob("bactopia-runs/snippy*/iqtree/core-snp.iqtree"))

    nonempty_core_aln = [p for p in core_aln if p.is_file() and p.stat().st_size > 0]
    nonempty_core_vcf = [p for p in core_vcf if p.is_file() and p.stat().st_size > 0]
    nonempty_distance = [p for p in distance_tsv if p.is_file() and p.stat().st_size > 0]
    nonempty_trees = [p for p in tree_files if p.is_file() and p.stat().st_size > 0]
    nonempty_iqtree = [p for p in iqtree_logs if p.is_file() and p.stat().st_size > 0]

    distance_rows = 0
    if nonempty_distance:
        with nonempty_distance[0].open() as handle:
            distance_rows = sum(1 for line in handle if line.strip())

    tree_sample_hits = 0
    if nonempty_trees:
        tree_text = nonempty_trees[0].read_text(errors="replace")
        tree_sample_hits = sum(1 for sample in sample_names if sample in tree_text)

    checks.extend(
        [
            {"name": "snippy_sample_dirs_at_least_3", "pass": len(snippy_dirs) >= 3, "detail": len(snippy_dirs)},
            {"name": "snippy_aligned_fastas", "pass": len(aligned_fastas) >= 3, "detail": len(aligned_fastas)},
            {"name": "snippy_filtered_vcfs", "pass": len(filtered_vcfs) >= 3, "detail": len(filtered_vcfs)},
            {"name": "snippy_core_alignment", "pass": bool(nonempty_core_aln), "detail": [str(p) for p in nonempty_core_aln[:3]]},
            {"name": "snippy_core_vcf", "pass": bool(nonempty_core_vcf), "detail": [str(p) for p in nonempty_core_vcf[:3]]},
            {"name": "snippy_distance_matrix", "pass": bool(nonempty_distance) and distance_rows >= 4, "detail": distance_rows},
            {"name": "snippy_iqtree_output", "pass": bool(nonempty_trees or nonempty_iqtree), "detail": [str(p) for p in (nonempty_trees + nonempty_iqtree)[:3]]},
            {"name": "snippy_tree_has_samples", "pass": tree_sample_hits >= 3, "detail": tree_sample_hits},
        ]
    )
    return {
        "snippy_sample_count": len(snippy_dirs),
        "snippy_sample_names": sample_names,
        "snippy_core_alignment": str(nonempty_core_aln[0]) if nonempty_core_aln else "",
        "snippy_core_vcf": str(nonempty_core_vcf[0]) if nonempty_core_vcf else "",
        "snippy_distance_matrix": str(nonempty_distance[0]) if nonempty_distance else "",
        "snippy_tree": str(nonempty_trees[0]) if nonempty_trees else "",
        "snippy_iqtree_report": str(nonempty_iqtree[0]) if nonempty_iqtree else "",
    }


def main() -> int:
    args = parse_args()
    checks: list[dict[str, object]] = []
    result_exists = args.result_dir.exists() and args.result_dir.is_dir()
    checks.append({"name": "result_dir_exists", "pass": result_exists, "detail": str(args.result_dir)})

    files = nonempty_files(args.result_dir) if result_exists else []
    checks.append({"name": "nonempty_files", "pass": len(files) >= args.min_files, "detail": len(files)})

    pipeline_info = list(args.result_dir.rglob("*pipeline*info*")) if result_exists else []
    versions = list(args.result_dir.rglob("*version*")) + list(args.result_dir.rglob("versions.yml")) if result_exists else []
    multiqc = list(args.result_dir.rglob("*multiqc*.html")) if result_exists else []

    checks.append({"name": "pipeline_info_or_versions", "pass": bool(pipeline_info or versions), "detail": len(pipeline_info) + len(versions)})
    checks.append({"name": "multiqc_optional", "pass": True, "detail": len(multiqc)})

    route_details: dict[str, object] = {}
    if result_exists and args.route == "bactopia_snippy":
        route_details = add_bactopia_snippy_checks(args.result_dir, checks)

    status = "PASS" if all(check["pass"] for check in checks if check["name"] != "multiqc_optional") else "FAIL"
    summary = {
        "status": status,
        "checked_utc": now_utc(),
        "route": args.route,
        "result_dir": str(args.result_dir),
        "nonempty_file_count": len(files),
        "example_files": [str(path) for path in files[:20]],
        "route_details": route_details,
        "checks": checks,
        "limitation": "Technical output assertion only; biological interpretation requires route-specific expected results.",
    }

    if args.json_output:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        args.json_output.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"STATUS\t{status}")
        print(f"NONEMPTY_FILES\t{len(files)}")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Assert that a pinned nf-core validation run produced meaningful outputs."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
import sys
from pathlib import Path
from typing import Iterable

PIPELINE_PATTERNS = {
    "taxprofiler": {
        "description": "non-empty taxonomic classification, report, or marker-profile output",
        "patterns": [
            "kraken2/**/*report*.txt",
            "kraken2/**/*report*.tsv",
            "kraken2/**/*classified*.txt",
            "kraken2/**/*kraken2*.txt",
            "kraken2/**/*kraken2*.tsv",
            "metaphlan/**/*metaphlan_profile.txt",
            "metaphlan/**/*.biom",
        ],
        "exclude": ["versions", "multiqc", "md5"],
    },
    "mag": {
        "description": "non-empty metagenome assembly FASTA plus QC/provenance output",
        "patterns": [
            "Assembly/**/*.fa",
            "Assembly/**/*.fasta",
            "Assembly/**/*.fna",
            "Assembly/**/*.fa.gz",
            "Assembly/**/*.fasta.gz",
            "Assembly/**/*.fna.gz",
            "assembly/**/*.fa",
            "assembly/**/*.fasta",
            "assembly/**/*.fna",
            "assembly/**/*.fa.gz",
            "assembly/**/*.fasta.gz",
            "assembly/**/*.fna.gz",
        ],
        "exclude": ["versions", "multiqc", "md5"],
    },
    "ampliseq": {
        "description": "non-empty ASV sequence or feature-table output plus QC/provenance output",
        "patterns": [
            "**/*ASV*.fasta",
            "**/*ASV*.fa",
            "**/*ASV*table*.tsv",
            "**/*asv*.fasta",
            "**/*asv*.fa",
            "**/*asv*table*.tsv",
            "**/*feature-table*.biom",
            "**/*feature_table*.biom",
            "**/*feature-table*.qza",
            "**/*rep-seqs*.qza",
            "**/*dada2*table*.tsv",
            "**/*dada2*sequence*.fasta",
        ],
        "exclude": ["versions", "multiqc", "md5", "log"],
    },
    "funcscan": {
        "description": "non-empty annotation or screening result",
        "patterns": [
            "**/*amrfinderplus*.tsv",
            "**/*amrfinder*.tsv",
            "**/*abricate*.tsv",
            "**/*abricate*.txt",
            "arg/abricate/**/*.txt",
            "arg/hamronization/abricate/**/*.tsv",
            "**/*deeparg*.tsv",
            "**/*arg*.tsv",
            "arg/fargene/**/results_summary.txt",
            "arg/fargene/**/*.out",
            "arg/fargene/**/*.fasta",
            "arg/fargene/**/*.tsv",
            "**/*fargene*.txt",
            "**/*resfinder*.tsv",
            "**/*antismash*.gbk",
            "**/*antismash*.json",
            "**/*gecco*.tsv",
            "**/*hmmsearch*.tsv",
            "**/*hmm*.tbl",
            "**/*ampcombi*.tsv",
            "**/*bakta*.tsv",
            "**/*prodigal*.gff",
            "**/*prodigal*.faa",
        ],
        "exclude": ["pipeline_info", "multiqc", "versions", "md5", "log"],
    },
}

FAIL_STATUSES = {"FAILED", "ABORTED", "ERR", "ERROR"}
CACHE_STATUSES = {"CACHED"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate outputs from an nf-core example run.")
    parser.add_argument("--pipeline", required=True, choices=sorted(PIPELINE_PATTERNS), help="Pipeline name.")
    parser.add_argument("--version", required=True, help="Pinned pipeline release.")
    parser.add_argument("--result-dir", required=True, help="Pipeline result directory.")
    parser.add_argument("--trace-file", action="append", default=[], help="Optional Nextflow trace file to inspect.")
    parser.add_argument("--log-file", action="append", default=[], help="Optional Nextflow or wrapper log to reference.")
    parser.add_argument(
        "--allow-failed-task",
        action="append",
        default=[],
        help="Regex for an expected failed/aborted trace task that the workflow deliberately ignored.",
    )
    parser.add_argument("--json-output", help="Optional JSON output path.")
    return parser.parse_args()


def file_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def non_empty(path: Path) -> bool:
    if not path.is_file() or file_size(path) <= 0:
        return False
    if path.suffix == ".gz":
        try:
            with gzip.open(path, "rt", errors="ignore") as handle:
                for line in handle:
                    if line.strip() and not line.startswith("#"):
                        return True
            return False
        except OSError:
            return False
    try:
        with path.open("r", errors="ignore") as handle:
            for line in handle:
                if line.strip() and not line.startswith("#"):
                    return True
        return file_size(path) > 0
    except UnicodeDecodeError:
        return file_size(path) > 0
    except OSError:
        return False


def excluded(path: Path, terms: Iterable[str]) -> bool:
    lower = str(path).lower()
    return any(term.lower() in lower for term in terms)


def find_pipeline_info(result_dir: Path) -> list[str]:
    patterns = [
        "pipeline_info/*",
        "**/pipeline_info/*",
        "**/*execution_report*.html",
        "**/*execution_trace*.txt",
        "**/*software_versions*.yml",
        "**/*software_versions*.yaml",
        "**/*versions*.yml",
        "**/*versions*.yaml",
    ]
    found: list[Path] = []
    for pattern in patterns:
        found.extend(path for path in result_dir.glob(pattern) if path.is_file() and file_size(path) > 0)
    return sorted({str(path) for path in found})


def inspect_trace(trace_files: list[Path]) -> dict[str, object]:
    inspected: list[str] = []
    failed: list[dict[str, str]] = []
    cached_count = 0
    task_count = 0

    for trace_file in trace_files:
        if not trace_file.exists() or file_size(trace_file) == 0:
            continue
        inspected.append(str(trace_file))
        try:
            with trace_file.open(newline="", errors="ignore") as handle:
                sample = handle.read(4096)
                handle.seek(0)
                dialect = csv.Sniffer().sniff(sample, delimiters="\t,") if sample.strip() else csv.excel_tab
                reader = csv.DictReader(handle, dialect=dialect)
                if not reader.fieldnames:
                    continue
                fields = {field.lower(): field for field in reader.fieldnames}
                status_field = fields.get("status")
                name_field = fields.get("name") or fields.get("process") or fields.get("task_id")
                hash_field = fields.get("hash")
                if not status_field:
                    continue
                for row in reader:
                    status = (row.get(status_field) or "").upper()
                    if status:
                        task_count += 1
                    if status in FAIL_STATUSES:
                        failed.append(
                            {
                                "trace": str(trace_file),
                                "status": status,
                                "task": row.get(name_field, "") if name_field else "",
                                "hash": row.get(hash_field, "") if hash_field else "",
                            }
                        )
                    if status in CACHE_STATUSES:
                        cached_count += 1
        except (csv.Error, OSError):
            text = trace_file.read_text(errors="ignore")
            for line in text.splitlines():
                if re.search(r"\b(FAILED|ABORTED)\b", line, flags=re.IGNORECASE):
                    failed.append({"trace": str(trace_file), "status": "FAILED_OR_ABORTED", "task": line[:200], "hash": ""})

    return {
        "inspected": inspected,
        "failed_tasks": failed,
        "task_count": task_count,
        "cached_count": cached_count,
    }


def find_biological_outputs(result_dir: Path, pipeline: str) -> list[dict[str, object]]:
    spec = PIPELINE_PATTERNS[pipeline]
    found: list[Path] = []
    for pattern in spec["patterns"]:
        for path in result_dir.glob(pattern):
            if path.is_file() and not excluded(path, spec["exclude"]):
                if non_empty(path):
                    found.append(path)
    unique = sorted({path.resolve() for path in found})
    return [{"path": str(path), "bytes": file_size(path)} for path in unique]


def main() -> int:
    args = parse_args()
    result_dir = Path(args.result_dir).expanduser().resolve()
    trace_files = [Path(item).expanduser().resolve() for item in args.trace_file]
    log_files = [Path(item).expanduser().resolve() for item in args.log_file]
    try:
        allowed_failed_task_patterns = [re.compile(pattern) for pattern in args.allow_failed_task]
    except re.error as exc:
        print(f"ERROR: invalid --allow-failed-task regex: {exc}", file=sys.stderr)
        return 2

    issues: list[str] = []
    limitations: list[str] = []
    status = "PASS"

    output_assertion = "PASS"
    output_issues: list[str] = []
    trace_issues: list[str] = []
    allowed_failed_tasks: list[dict[str, str]] = []
    unexpected_failed_tasks: list[dict[str, str]] = []

    if not result_dir.exists():
        status = "BLOCKED"
        output_assertion = "BLOCKED"
        issues.append(f"Result directory does not exist: {result_dir}")
        pipeline_info: list[str] = []
        outputs: list[dict[str, object]] = []
        trace = {"inspected": [], "failed_tasks": [], "task_count": 0, "cached_count": 0}
    else:
        pipeline_info = find_pipeline_info(result_dir)
        outputs = find_biological_outputs(result_dir, args.pipeline)
        trace_candidates = trace_files[:]
        trace_candidates.extend(result_dir.glob("**/*trace*.txt"))
        trace_candidates.extend(result_dir.glob("**/*execution_trace*.txt"))
        trace = inspect_trace(sorted({path for path in trace_candidates}))
        for failed_task in trace["failed_tasks"]:
            haystack = " ".join(str(value) for value in failed_task.values())
            if any(pattern.search(haystack) for pattern in allowed_failed_task_patterns):
                allowed_failed_tasks.append(failed_task)
            else:
                unexpected_failed_tasks.append(failed_task)
        trace["allowed_failed_tasks"] = allowed_failed_tasks
        trace["unexpected_failed_tasks"] = unexpected_failed_tasks

        if not pipeline_info:
            output_issues.append("No non-empty pipeline_info, execution report, execution trace, or versions file was found.")
        if not outputs:
            output_issues.append(f"No {PIPELINE_PATTERNS[args.pipeline]['description']} was found.")
        if allowed_failed_tasks:
            limitations.append(
                f"Allowed {len(allowed_failed_tasks)} expected failed/aborted trace task(s): {', '.join(args.allow_failed_task)}"
            )
        if unexpected_failed_tasks:
            trace_issues.append(f"Found {len(unexpected_failed_tasks)} unexpected failed or aborted task(s) in execution trace.")

        if output_issues:
            output_assertion = "FAIL"
            status = "FAIL"
        elif trace_issues:
            output_assertion = "PASS"
            status = "FAIL"
        elif allowed_failed_tasks:
            output_assertion = "PASS"
            status = "PASS_WITH_LIMITATIONS"
        else:
            output_assertion = "PASS"
            status = "PASS"
        issues = output_issues + trace_issues

    result = {
        "pipeline": args.pipeline,
        "version": args.version,
        "result_directory": str(result_dir),
        "status": status,
        "output_assertion": output_assertion,
        "expected_output": PIPELINE_PATTERNS[args.pipeline]["description"],
        "issues": issues,
        "limitations": limitations,
        "pipeline_info_files": pipeline_info[:25],
        "biological_outputs": outputs[:50],
        "trace": trace,
        "allowed_failed_task_patterns": args.allow_failed_task,
        "logs": [str(path) for path in log_files],
    }

    payload = json.dumps(result, indent=2, sort_keys=True)
    print(payload)
    if args.json_output:
        out = Path(args.json_output).expanduser().resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload + "\n")

    if status in {"PASS", "PASS_WITH_LIMITATIONS"}:
        return 0
    if status == "BLOCKED":
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

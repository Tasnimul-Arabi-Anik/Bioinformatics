#!/usr/bin/env python3
"""Audit real project readiness before launching nf-core analyses."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


ROOT_DIR = Path(__file__).resolve().parents[1]
SHARED_TAXPROFILER_STORAGE_SHEET = ROOT_DIR / "03_databases" / "taxprofiler" / "pluspf_16_2026-02-26_storage_databases.csv"
SHARED_TAXPROFILER_WORKSPACE_SHEET = ROOT_DIR / "03_databases" / "taxprofiler" / "pluspf_16_2026-02-26_databases.csv"
MASTER_COLUMNS = [
    "sample",
    "project",
    "input_type",
    "platform",
    "read1",
    "read2",
    "long_reads",
    "assembly",
    "bins",
    "host",
    "group",
    "source",
    "collection_date",
    "notes",
]
VALID_INPUT_TYPES = {"shotgun", "amplicon", "longread", "assembly", "mag"}
FASTQ_SUFFIXES = (".fastq.gz", ".fq.gz")
FASTA_SUFFIXES = (".fasta", ".fa", ".fna", ".fasta.gz", ".fa.gz", ".fna.gz")
CONTROL_GROUPS = {"control", "negative_control", "positive_control", "blank", "mock"}
ISSUE_RANK = {"ERROR": 0, "WARN": 1, "INFO": 2}
ROUTE_TO_MANIFEST_ROUTE = {
    "taxprofiler": "shotgun_taxonomy",
    "mag": "shotgun_mag",
    "ampliseq": "amplicon",
    "funcscan": "functional_screening",
}
ASSERTION_STUBS = {
    "taxprofiler": "11_taxprofiler_assert.sh",
    "mag": "21_mag_assert.sh",
    "ampliseq": "31_ampliseq_assert.sh",
    "funcscan": "41_funcscan_assert.sh",
}
ASSERTION_OUTPUTS = {
    "taxprofiler": "08_reports/project_readiness/{project}/taxprofiler_pilot_001_output_assertion.json",
    "mag": "08_reports/project_readiness/{project}/{project}_mag_run_001_mag_output_assertion.md",
    "ampliseq": "08_reports/project_readiness/{project}/ampliseq_run_001_output_assertion.json",
    "funcscan": "08_reports/project_readiness/{project}/funcscan_run_001_output_assertion.json",
}
REPORTING_GATES = {
    "taxprofiler": "Do not interpret taxonomy until output assertion passes and database decision is selected or explicitly accepted.",
    "mag": "Do not report MAG recovery until assembly/bin/provenance assertion passes and MAG quality/taxonomy decisions are documented.",
    "ampliseq": "Do not interpret ASV taxonomy until output assertion passes and primer/reference decisions are ready or explicitly limited.",
    "funcscan": "Do not interpret functions, ARGs, BGCs, or AMP candidates until output assertion passes and database scope/threshold limitations are recorded.",
}
INELIGIBLE_ROUTE_GATES = {
    "taxprofiler": "No eligible shotgun rows were found; do not run taxprofiler unless shotgun metadata and route decisions are added.",
    "mag": "No eligible shotgun rows were found; do not run MAG recovery unless shotgun metadata, route decisions, and assembly/binning justification are added.",
    "ampliseq": "No eligible amplicon rows were found; do not run ampliseq unless amplicon metadata, primers, and route decisions are added.",
    "funcscan": "No eligible assembly or MAG rows were found; do not run funcscan unless contig/bin inputs and functional-screening decisions are added.",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit a real project metadata sheet, report readiness, and optionally "
            "write nf-core samplesheets without modifying raw data."
        )
    )
    parser.add_argument("--project", help="Project name to audit.")
    parser.add_argument(
        "--metadata",
        help="Master metadata CSV. Defaults to 01_metadata/<project>/master_metadata.csv.",
    )
    parser.add_argument(
        "--outdir",
        help="Report directory. Defaults to 08_reports/project_readiness/<project>.",
    )
    parser.add_argument(
        "--samplesheet-root",
        default=str(ROOT_DIR / "02_samplesheets"),
        help="Root for generated samplesheets when --write-samplesheets is used.",
    )
    parser.add_argument(
        "--write-samplesheets",
        action="store_true",
        help="Write route-specific samplesheets only if no blocking validation errors are found.",
    )
    parser.add_argument("--force", action="store_true", help="Overwrite generated samplesheets.")
    parser.add_argument(
        "--assert-route",
        choices=["taxprofiler", "mag", "ampliseq", "funcscan"],
        help=(
            "After auditing, fail unless the named route has eligible rows and an executable "
            "next command. Route warnings require METAGENOME_ACCEPT_ROUTE_WARNINGS=yes."
        ),
    )
    parser.add_argument(
        "--list-projects",
        action="store_true",
        help="List candidate projects discovered under 00_raw, 01_metadata, and 02_samplesheets.",
    )
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON to stdout.")
    parser.add_argument(
        "--max-workspace-gb",
        type=int,
        default=500,
        help="Report FAIL if workspace usage is already at or above this soft cap.",
    )
    return parser.parse_args()


def clean(value: object) -> str:
    return str(value or "").strip()


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https", "ftp", "s3", "gs"}


def resolve_path(value: str) -> Path:
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    return (ROOT_DIR / path).resolve()


def display_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT_DIR))
    except ValueError:
        return str(path)


def is_fastq(value: str) -> bool:
    return value.lower().endswith(FASTQ_SUFFIXES)


def is_fasta(value: str | Path) -> bool:
    return str(value).lower().endswith(FASTA_SUFFIXES)


def valid_project_name(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9._-]+", value))


def workspace_usage_gb() -> int | None:
    try:
        result = subprocess.run(
            ["du", "-s", "-BG", str(ROOT_DIR)],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    value = result.stdout.split()[0].rstrip("G")
    return int(value) if value.isdigit() else None


def discover_projects() -> list[dict[str, str]]:
    names: set[str] = set()
    for base in ("00_raw", "01_metadata", "02_samplesheets"):
        root = ROOT_DIR / base
        if not root.exists():
            continue
        for child in root.iterdir():
            if child.is_dir() and not child.name.startswith("_"):
                names.add(child.name)
    rows: list[dict[str, str]] = []
    for name in sorted(names):
        rows.append(
            {
                "project": name,
                "raw_dir": str((ROOT_DIR / "00_raw" / name).exists()).lower(),
                "metadata_dir": str((ROOT_DIR / "01_metadata" / name).exists()).lower(),
                "samplesheet_dir": str((ROOT_DIR / "02_samplesheets" / name).exists()).lower(),
                "default_metadata": display_path(ROOT_DIR / "01_metadata" / name / "master_metadata.csv"),
                "metadata_exists": str((ROOT_DIR / "01_metadata" / name / "master_metadata.csv").exists()).lower(),
            }
        )
    return rows


def print_project_list(rows: list[dict[str, str]]) -> int:
    if not rows:
        print("No real project directories found under 00_raw, 01_metadata, or 02_samplesheets.")
        return 0
    fieldnames = ["project", "raw_dir", "metadata_dir", "samplesheet_dir", "metadata_exists", "default_metadata"]
    writer = csv.DictWriter(sys.stdout, fieldnames=fieldnames, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return 0


class Audit:
    def __init__(self, project: str, metadata: Path, outdir: Path, samplesheet_root: Path, max_workspace_gb: int) -> None:
        self.project = project
        self.metadata = metadata
        self.outdir = outdir
        self.samplesheet_dir = samplesheet_root / project
        self.max_workspace_gb = max_workspace_gb
        self.issues: list[dict[str, object]] = []
        self.rows: list[dict[str, str]] = []
        self.taxprofiler_rows: list[dict[str, str]] = []
        self.mag_rows: list[dict[str, str]] = []
        self.ampliseq_rows: list[dict[str, str]] = []
        self.funcscan_rows: list[dict[str, str]] = []
        self.generated: list[str] = []
        self.timestamp = now_utc()

    def add_issue(self, severity: str, code: str, message: str, line: int | str = "", sample: str = "", route: str = "") -> None:
        self.issues.append(
            {
                "severity": severity,
                "code": code,
                "line": line,
                "sample": sample,
                "route": route,
                "message": message,
            }
        )

    def has_errors(self) -> bool:
        return any(issue["severity"] == "ERROR" for issue in self.issues)

    def status(self) -> str:
        if self.has_errors():
            return "FAIL"
        if any(issue["severity"] == "WARN" for issue in self.issues):
            return "WARN"
        return "PASS"

    def validate_file(
        self,
        value: str,
        *,
        label: str,
        sample: str,
        line: int,
        route: str,
        suffix_kind: str,
        required: bool,
        allow_dir: bool = False,
    ) -> tuple[bool, str]:
        if not value:
            if required:
                self.add_issue("ERROR", "missing_path", f"Missing required {label} path.", line, sample, route)
            return False, ""
        if is_url(value):
            if suffix_kind == "fastq" and not is_fastq(value):
                self.add_issue("ERROR", "bad_fastq_extension", f"{label} URL should end in .fastq.gz or .fq.gz: {value}", line, sample, route)
                return False, value
            if suffix_kind == "fasta" and not is_fasta(value):
                self.add_issue("ERROR", "bad_fasta_extension", f"{label} URL should look like FASTA: {value}", line, sample, route)
                return False, value
            return True, value

        path = resolve_path(value)
        if not path.exists():
            self.add_issue("ERROR", "missing_path", f"{label} path does not exist: {path}", line, sample, route)
            return False, str(path)
        if path.is_dir():
            if not allow_dir:
                self.add_issue("ERROR", "expected_file", f"{label} must be a file, not a directory: {path}", line, sample, route)
                return False, str(path)
            fasta_files = [p for p in path.iterdir() if p.is_file() and is_fasta(p)]
            if suffix_kind == "fasta" and not fasta_files:
                self.add_issue("ERROR", "no_fasta_in_directory", f"No FASTA files found in {label} directory: {path}", line, sample, route)
                return False, str(path)
            return True, str(path)
        if path.stat().st_size == 0:
            self.add_issue("ERROR", "empty_file", f"{label} file is empty: {path}", line, sample, route)
            return False, str(path)
        if suffix_kind == "fastq" and not is_fastq(str(path)):
            self.add_issue("ERROR", "bad_fastq_extension", f"{label} should end in .fastq.gz or .fq.gz: {path}", line, sample, route)
            return False, str(path)
        if suffix_kind == "fasta" and not is_fasta(path):
            self.add_issue("ERROR", "bad_fasta_extension", f"{label} should look like FASTA: {path}", line, sample, route)
            return False, str(path)
        return True, str(path)

    def validate_metadata(self) -> None:
        usage = workspace_usage_gb()
        if usage is None:
            self.add_issue("WARN", "workspace_size_unknown", "Could not determine workspace disk usage.")
        elif usage >= self.max_workspace_gb:
            self.add_issue("ERROR", "workspace_cap_reached", f"Workspace is {usage} GB, at or above the {self.max_workspace_gb} GB cap.")

        if not valid_project_name(self.project):
            self.add_issue("ERROR", "bad_project_name", "Project may contain only letters, numbers, dot, underscore, and hyphen.")
            return
        if not self.metadata.exists():
            self.add_issue("ERROR", "metadata_missing", f"Metadata file not found: {self.metadata}")
            return

        with self.metadata.open(newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                self.add_issue("ERROR", "metadata_no_header", "Metadata file has no header row.")
                return
            missing = [column for column in MASTER_COLUMNS if column not in reader.fieldnames]
            if missing:
                self.add_issue("ERROR", "metadata_missing_columns", f"Metadata missing required columns: {', '.join(missing)}")
                return
            for line, row in enumerate(reader, start=2):
                row = {key: clean(value) for key, value in row.items()}
                row_project = row.get("project", "")
                if row_project and row_project != self.project:
                    continue
                if not row_project:
                    self.add_issue("WARN", "missing_project", "Project column is empty; treating row as part of the requested project.", line, row.get("sample", ""))
                    row["project"] = self.project
                self.rows.append({**row, "_line": str(line)})

        if not self.rows:
            self.add_issue("ERROR", "no_project_rows", f"No metadata rows found for project: {self.project}")
            return

        sample_counts = Counter(row.get("sample", "") for row in self.rows if row.get("sample", ""))
        for sample, count in sorted(sample_counts.items()):
            if count > 1:
                self.add_issue("WARN", "duplicate_sample", f"Sample appears {count} times; confirm this is intentional.", "", sample)

        for row in self.rows:
            self.validate_row(row)

        self.validate_route_requirements()

    def validate_row(self, row: dict[str, str]) -> None:
        line = int(row["_line"])
        sample = row.get("sample", "")
        input_type = row.get("input_type", "").lower()
        if not sample:
            self.add_issue("ERROR", "missing_sample", "Sample is required.", line)
            return
        if not input_type:
            self.add_issue("ERROR", "missing_input_type", "input_type is required.", line, sample)
            return
        if input_type not in VALID_INPUT_TYPES:
            self.add_issue("ERROR", "unsupported_input_type", f"Unsupported input_type: {input_type}", line, sample)
            return

        for column in ("host", "group", "source", "collection_date"):
            if not row.get(column, ""):
                self.add_issue("WARN", f"missing_{column}", f"Metadata column {column} is empty.", line, sample)

        if input_type == "shotgun":
            self.validate_shotgun(row, line, sample)
        elif input_type == "amplicon":
            self.validate_amplicon(row, line, sample)
        elif input_type == "longread":
            self.validate_longread(row, line, sample)
        elif input_type in {"assembly", "mag"}:
            self.validate_fasta_input(row, line, sample, input_type)

    def validate_shotgun(self, row: dict[str, str], line: int, sample: str) -> None:
        ok1, read1 = self.validate_file(row.get("read1", ""), label="read1", sample=sample, line=line, route="shotgun", suffix_kind="fastq", required=True)
        ok2, read2 = self.validate_file(row.get("read2", ""), label="read2", sample=sample, line=line, route="shotgun", suffix_kind="fastq", required=True)
        long_ok, long_reads = self.validate_file(row.get("long_reads", ""), label="long_reads", sample=sample, line=line, route="shotgun", suffix_kind="fastq", required=False)
        if ok1 and ok2:
            platform = row.get("platform") or "ILLUMINA"
            self.taxprofiler_rows.append(
                {
                    "sample": sample,
                    "instrument_platform": platform,
                    "fastq_1": read1,
                    "fastq_2": read2,
                    "fasta": "",
                }
            )
            self.mag_rows.append(
                {
                    "sample": sample,
                    "group": row.get("group") or "0",
                    "short_reads_1": read1,
                    "short_reads_2": read2,
                    "long_reads": long_reads if long_ok else "",
                    "short_reads_platform": platform,
                    "long_reads_platform": "OXFORD_NANOPORE" if long_reads else "",
                }
            )

    def validate_amplicon(self, row: dict[str, str], line: int, sample: str) -> None:
        ok1, read1 = self.validate_file(row.get("read1", ""), label="read1", sample=sample, line=line, route="ampliseq", suffix_kind="fastq", required=True)
        ok2, read2 = self.validate_file(row.get("read2", ""), label="read2", sample=sample, line=line, route="ampliseq", suffix_kind="fastq", required=True)
        if ok1 and ok2:
            self.ampliseq_rows.append(
                {
                    "sample": sample,
                    "fastq_1": read1,
                    "fastq_2": read2,
                    "run": sample,
                }
            )

    def validate_longread(self, row: dict[str, str], line: int, sample: str) -> None:
        ok, long_reads = self.validate_file(row.get("long_reads", ""), label="long_reads", sample=sample, line=line, route="longread", suffix_kind="fastq", required=True)
        if ok:
            self.add_issue("WARN", "longread_route_review", "Long-read-only metagenome route needs manual review before nf-core/mag.", line, sample, "mag")
            self.mag_rows.append(
                {
                    "sample": sample,
                    "group": row.get("group") or "0",
                    "short_reads_1": "",
                    "short_reads_2": "",
                    "long_reads": long_reads,
                    "short_reads_platform": "",
                    "long_reads_platform": row.get("platform") or "OXFORD_NANOPORE",
                }
            )

    def validate_fasta_input(self, row: dict[str, str], line: int, sample: str, input_type: str) -> None:
        assembly = row.get("assembly", "")
        bins = row.get("bins", "")
        if input_type == "assembly" and not assembly:
            self.add_issue("ERROR", "missing_assembly", "assembly input_type requires an assembly FASTA path.", line, sample, "funcscan")
        if input_type == "mag" and not bins:
            self.add_issue("ERROR", "missing_bins", "mag input_type requires a bins FASTA path or directory.", line, sample, "funcscan")
        if assembly:
            ok, path = self.validate_file(assembly, label="assembly", sample=sample, line=line, route="funcscan", suffix_kind="fasta", required=True, allow_dir=False)
            if ok:
                self.funcscan_rows.append({"sample": f"{sample}_assembly", "fasta": path})
        if bins:
            ok, path_value = self.validate_file(bins, label="bins", sample=sample, line=line, route="funcscan", suffix_kind="fasta", required=True, allow_dir=True)
            if ok:
                path = Path(path_value)
                if not is_url(path_value) and path.is_dir():
                    for fasta in sorted(p for p in path.iterdir() if p.is_file() and is_fasta(p)):
                        self.funcscan_rows.append({"sample": f"{sample}_{fasta.stem.replace('.', '_')}", "fasta": str(fasta)})
                else:
                    self.funcscan_rows.append({"sample": f"{sample}_bins", "fasta": path_value})

    def database_decision_rows(self, path: Path) -> list[dict[str, str]]:
        try:
            with path.open(newline="") as handle:
                reader = csv.DictReader(handle, delimiter="\t")
                if not reader.fieldnames:
                    return []
                return [{key: clean(value) for key, value in row.items()} for row in reader]
        except OSError as exc:
            self.add_issue(
                "WARN",
                "database_decision_manifest_unreadable",
                f"Could not read database decision manifest {path}: {exc}",
                route="ampliseq",
            )
            return []

    def amplicon_taxonomy_rows(self, path: Path) -> list[dict[str, str]]:
        rows = self.database_decision_rows(path)
        return [
            row
            for row in rows
            if row.get("route") == "amplicon"
            and "taxonomy_reference" in row.get("database_role", "")
        ]

    def format_database_choice(self, row: dict[str, str]) -> str:
        parts = [row.get("database_name", "unnamed reference")]
        if row.get("version_or_build"):
            parts.append(row["version_or_build"])
        status = row.get("status", "")
        selected = row.get("selected", "")
        if status or selected:
            parts.append(f"status={status or 'unset'}, selected={selected or 'unset'}")
        if row.get("expected_size_gb"):
            parts.append(f"expected_size_gb={row['expected_size_gb']}")
        if row.get("input_required"):
            parts.append(f"input={row['input_required']}")
        if row.get("interpreted_output"):
            parts.append(f"interpreted_output={row['interpreted_output']}")
        if row.get("source_url"):
            parts.append(f"source_url={row['source_url']}")
        if row.get("license_or_reuse"):
            parts.append(f"license_or_reuse={row['license_or_reuse']}")
        if row.get("path_or_url"):
            parts.append(f"path_or_url={row['path_or_url']}")
        return parts[0] + " (" + "; ".join(parts[1:]) + ")" if len(parts) > 1 else parts[0]

    def database_rows_for_route(self, project_route: str) -> list[dict[str, str]]:
        path = ROOT_DIR / "01_metadata" / self.project / "database_decision_manifest.tsv"
        rows = self.database_decision_rows(path) if path.exists() else []
        route_map = {
            "taxprofiler": "shotgun_taxonomy",
            "mag": "shotgun_mag",
            "ampliseq": "amplicon",
            "funcscan": "functional_screening",
        }
        manifest_route = route_map.get(project_route, project_route)
        return [row for row in rows if row.get("route") == manifest_route]

    def database_decision_summary(self, project_route: str) -> str:
        rows = self.database_rows_for_route(project_route)
        if not rows:
            return ""
        selected = [
            row for row in rows
            if row.get("selected", "").lower() in {"yes", "selected", "true"}
            and row.get("status", "").lower() in {"ready", "planned"}
        ]
        if selected:
            def selected_rank(row: dict[str, str]) -> tuple[int, int, str]:
                status_rank = 0 if row.get("status", "").lower() == "ready" else 1
                role = row.get("database_role", "").lower()
                reference_rank = 0 if ("reference" in role or "database" in role or "kraken" in role or "amr" in role) else 1
                return (status_rank, reference_rank, row.get("database_name", ""))

            return self.format_database_choice(sorted(selected, key=selected_rank)[0])
        candidates = [row for row in rows if row.get("selected", "").lower() == "candidate"]
        if candidates:
            return "candidate: " + self.format_database_choice(candidates[0])
        deferred = [row for row in rows if row.get("status", "").lower() in {"needs_decision", "deferred", "blocked"}]
        if deferred:
            return "not selected: " + self.format_database_choice(deferred[0])
        return ""

    def ampliseq_reference_is_ready(self, path: Path) -> bool:
        return any(
            row.get("selected", "").lower() in {"yes", "selected", "true"}
            and row.get("status", "").lower() == "ready"
            for row in self.amplicon_taxonomy_rows(path)
        )

    def ampliseq_reference_gate_message(self, path: Path) -> str:
        taxonomy_rows = self.amplicon_taxonomy_rows(path)
        if not taxonomy_rows:
            return (
                "Assay decision and primer provenance are documented, but no amplicon "
                "taxonomy-reference rows were found in database_decision_manifest.tsv. "
                "Keep --skip_taxonomy before interpreting taxa. Biological treatment "
                "groups are not decontam controls."
            )

        selected_ready = [
            row
            for row in taxonomy_rows
            if row.get("selected", "").lower() in {"yes", "selected", "true"}
            and row.get("status", "").lower() in {"ready", "planned"}
        ]
        if selected_ready:
            choice = selected_ready[0]
            return (
                "Amplicon taxonomy reference is selected in database_decision_manifest.tsv: "
                f"{self.format_database_choice(choice)}. Before interpreting taxonomy, "
                "run or document a separate taxonomy-enabled command with exact nf-core "
                "parameters and limitations; the current run_002_qc_asv_only remains a "
                "QC/ASV-only result. Biological treatment groups are not decontam controls."
            )

        def candidate_rank(row: dict[str, str]) -> tuple[int, int, str]:
            haystack = " ".join([row.get("biological_reason", ""), row.get("notes", "")]).lower()
            recommended = 0 if "recommended" in haystack else 1
            blocked = 1 if row.get("status", "").lower() == "blocked" else 0
            return (recommended, blocked, row.get("database_name", ""))

        candidates = sorted(taxonomy_rows, key=candidate_rank)
        leading = candidates[0]
        return (
            "Amplicon taxonomy remains intentionally gated: no 16S taxonomy reference "
            "row is selected as ready/planned in database_decision_manifest.tsv. "
            f"Current leading candidate is {self.format_database_choice(leading)}. "
            "Run the current command only as QC/ASV-only with --skip_taxonomy; before "
            "taxonomy interpretation, mark a reference selected/planned and create a "
            "separate taxonomy-enabled command. Biological treatment groups are not "
            "decontam controls."
        )

    def validate_route_requirements(self) -> None:
        if self.taxprofiler_rows:
            if not self.taxprofiler_database_sheet().exists():
                self.add_issue(
                    "WARN",
                    "taxprofiler_database_sheet_missing",
                    f"Create database sheet before running taxprofiler: {self.taxprofiler_database_sheet()}",
                    route="taxprofiler",
                )
        if self.ampliseq_rows:
            metadata = ROOT_DIR / "01_metadata" / self.project / "ampliseq_metadata.tsv"
            if not metadata.exists():
                self.add_issue("WARN", "ampliseq_metadata_missing", f"Create ampliseq metadata before running: {metadata}", route="ampliseq")
            assay_decision = ROOT_DIR / "01_metadata" / self.project / "ampliseq_assay_decision.md"
            database_decisions = ROOT_DIR / "01_metadata" / self.project / "database_decision_manifest.tsv"
            if assay_decision.exists() and database_decisions.exists():
                if not self.ampliseq_reference_is_ready(database_decisions):
                    self.add_issue(
                        "WARN",
                        "ampliseq_reference_manual_gate",
                        self.ampliseq_reference_gate_message(database_decisions),
                        route="ampliseq",
                    )
            else:
                self.add_issue(
                    "WARN",
                    "ampliseq_primers_required",
                    "Confirm marker, primers, whether primers were already removed, and whether real negative controls exist before running ampliseq. Biological control groups are not decontam controls.",
                    route="ampliseq",
                )
        if self.mag_rows:
            self.add_issue("WARN", "mag_manual_gate", "Run nf-core/mag only after confirming assembly/MAG recovery is biologically justified by depth and project goals.", route="mag")
        if self.funcscan_rows:
            self.add_issue("WARN", "funcscan_manual_gate", "Run funcscan only on contigs/MAGs good enough to support functional interpretation.", route="funcscan")

    def taxprofiler_database_sheet(self) -> Path:
        candidates = [
            ROOT_DIR / "03_databases" / "taxprofiler" / f"{self.project}_databases.csv",
            ROOT_DIR / "02_samplesheets" / self.project / "taxprofiler_databases.csv",
            SHARED_TAXPROFILER_STORAGE_SHEET,
            SHARED_TAXPROFILER_WORKSPACE_SHEET,
        ]
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return candidates[0]

    def output_paths(self) -> dict[str, Path]:
        return {
            "taxprofiler": self.samplesheet_dir / "taxprofiler_samplesheet.csv",
            "mag": self.samplesheet_dir / "mag_samplesheet.csv",
            "ampliseq": self.samplesheet_dir / "ampliseq_samplesheet.tsv",
            "funcscan": self.samplesheet_dir / "funcscan_samplesheet.csv",
        }

    def preflight_samplesheet_writes(self, force: bool) -> None:
        if self.has_errors():
            return
        outputs = self.output_paths()
        planned = []
        if self.taxprofiler_rows:
            planned.append(outputs["taxprofiler"])
        if self.mag_rows:
            planned.append(outputs["mag"])
        if self.ampliseq_rows:
            planned.append(outputs["ampliseq"])
        if self.funcscan_rows:
            planned.append(outputs["funcscan"])
        for path in planned:
            if path.exists() and not force:
                self.add_issue("ERROR", "samplesheet_exists", f"Samplesheet exists; use --force to overwrite: {path}")

    def write_samplesheets(self) -> None:
        if self.has_errors():
            return
        self.samplesheet_dir.mkdir(parents=True, exist_ok=True)
        outputs = self.output_paths()
        if self.taxprofiler_rows:
            rows = []
            accessions = run_accessions([row["sample"] for row in self.taxprofiler_rows])
            for idx, row in enumerate(self.taxprofiler_rows):
                rows.append({"run_accession": accessions[idx], **row})
            self.write_csv(outputs["taxprofiler"], ["sample", "run_accession", "instrument_platform", "fastq_1", "fastq_2", "fasta"], rows)
        if self.mag_rows:
            self.write_csv(
                outputs["mag"],
                ["sample", "group", "short_reads_1", "short_reads_2", "long_reads", "short_reads_platform", "long_reads_platform"],
                self.mag_rows,
            )
        if self.ampliseq_rows:
            self.write_tsv(outputs["ampliseq"], ["sample", "fastq_1", "fastq_2", "run"], self.ampliseq_rows)
        if self.funcscan_rows:
            self.write_csv(outputs["funcscan"], ["sample", "fasta"], self.funcscan_rows)

    def write_csv(self, path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
        with path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        self.generated.append(str(path))

    def write_tsv(self, path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
        with path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
            writer.writeheader()
            writer.writerows(rows)
        self.generated.append(str(path))

    def route_issue_summary(self, route: str) -> tuple[str, str]:
        route_issues = [
            issue
            for issue in self.issues
            if issue.get("route") == route and issue.get("severity") in {"ERROR", "WARN"}
        ]
        codes = ";".join(str(issue["code"]) for issue in route_issues)
        messages = " | ".join(str(issue["message"]) for issue in route_issues)
        return codes, messages

    def run_manifest_rows(self) -> list[dict[str, str]]:
        path = ROOT_DIR / "06_runs" / self.project / "project_run_manifest.tsv"
        if not path.exists():
            return []
        try:
            with path.open(newline="") as handle:
                reader = csv.DictReader(handle, delimiter="\t")
                return [{key: clean(value) for key, value in row.items()} for row in reader]
        except OSError:
            return []

    def route_manifest_rows(self, route: str) -> list[dict[str, str]]:
        manifest_route = ROUTE_TO_MANIFEST_ROUTE.get(route, route)
        return [row for row in self.run_manifest_rows() if row.get("route") == manifest_route]

    def preferred_route_manifest_row(self, route: str) -> dict[str, str] | None:
        rows = self.route_manifest_rows(route)
        if not rows:
            return None

        def row_key(item: tuple[int, dict[str, str]]) -> tuple[int, str, int]:
            index, row = item
            status = clean(row.get("status")).lower()
            status_rank = 1 if status in {"planned", "running", "pass", "pass_with_limitations"} else 0
            return (status_rank, clean(row.get("created_utc")), index)

        return max(enumerate(rows), key=row_key)[1]

    def route_manifest_summary(self, route: str) -> str:
        manifest_route = ROUTE_TO_MANIFEST_ROUTE.get(route, route)
        rows = self.route_manifest_rows(route)
        if not rows:
            return ""
        counts = Counter(clean(row.get("assertion_status", "")) or "blank" for row in rows)
        return (
            f"Run manifest rows for {manifest_route}: {len(rows)}; "
            f"assertion_status_counts={json.dumps(dict(sorted(counts.items())), sort_keys=True)}; "
            f"manifest=06_runs/{self.project}/project_run_manifest.tsv."
        )

    def assertion_command(self, route: str) -> str:
        stub = ASSERTION_STUBS.get(route)
        if stub:
            path = ROOT_DIR / "06_runs" / self.project / "commands" / stub
            if path.exists():
                return f"bash {display_path(path)}"
        if route in {"taxprofiler", "ampliseq", "funcscan"}:
            versions = {"taxprofiler": "2.0.0", "ampliseq": "2.17.0", "funcscan": "3.0.0"}
            result_dirs = {
                "taxprofiler": f"07_results/{self.project}/taxprofiler/pilot_001",
                "ampliseq": f"07_results/{self.project}/ampliseq/run_001",
                "funcscan": f"07_results/{self.project}/funcscan/run_001",
            }
            return (
                "python3 09_scripts/check_validation_outputs.py "
                f"--pipeline {route} --version {versions[route]} --result-dir {result_dirs[route]}"
            )
        if route == "mag":
            return (
                "python3 09_scripts/17_assert_mag_reproduction.py "
                f"--id {self.project}_mag_run_001 --result-dir 07_results/{self.project}/mag/run_001 "
                f"--outdir 08_reports/project_readiness/{self.project} --claim-mode technical --expected-assembly-min-bp 1 --expected-bin-min 0"
            )
        return ""

    def assertion_output(self, route: str) -> str:
        manifest_row = self.preferred_route_manifest_row(route)
        if manifest_row and clean(manifest_row.get("assertion_output")):
            return clean(manifest_row["assertion_output"]).replace("<project>", self.project)
        template = ASSERTION_OUTPUTS.get(route, "")
        return template.format(project=self.project) if template else ""

    def reporting_gate(self, route: str) -> str:
        gate = REPORTING_GATES.get(route, "")
        manifest = self.route_manifest_summary(route)
        return f"{manifest} {gate}".strip() if manifest else gate

    def ineligible_reporting_gate(self, route: str) -> str:
        gate = INELIGIBLE_ROUTE_GATES.get(route, "No eligible rows were found; do not run this route until metadata and route decisions are updated.")
        manifest = self.route_manifest_summary(route)
        return f"{manifest} {gate}".strip() if manifest else gate

    def route_record(self, route: str, eligible_rows: int, samplesheet: Path, next_command: str) -> dict[str, object]:
        issue_codes, issue_messages = self.route_issue_summary(route)
        route_is_eligible = eligible_rows > 0
        return {
            "route": route,
            "eligible_rows": eligible_rows,
            "samplesheet": str(samplesheet),
            "database_decision": self.database_decision_summary(route),
            "route_issue_codes": issue_codes,
            "route_issue_messages": issue_messages,
            "next_command": next_command if route_is_eligible else "",
            "assertion_command": self.assertion_command(route) if route_is_eligible else "",
            "assertion_output": self.assertion_output(route) if route_is_eligible else "",
            "reporting_gate": self.reporting_gate(route) if route_is_eligible else self.ineligible_reporting_gate(route),
        }

    def routes(self) -> list[dict[str, object]]:
        routes = [
            self.route_record(
                "taxprofiler",
                len(self.taxprofiler_rows),
                self.output_paths()["taxprofiler"],
                self.taxprofiler_command(),
            ),
            self.route_record(
                "mag",
                len(self.mag_rows),
                self.output_paths()["mag"],
                self.mag_command(),
            ),
            self.route_record(
                "ampliseq",
                len(self.ampliseq_rows),
                self.output_paths()["ampliseq"],
                self.ampliseq_command(),
            ),
            self.route_record(
                "funcscan",
                len(self.funcscan_rows),
                self.output_paths()["funcscan"],
                self.funcscan_command(),
            ),
        ]
        return routes

    def assert_route_ready(self, route_name: str) -> bool:
        route_by_name = {str(route["route"]): route for route in self.routes()}
        route = route_by_name.get(route_name)
        if route is None:
            print(f"ERROR: route is not present in readiness output: {route_name}", file=sys.stderr)
            return False
        eligible_rows = int(route.get("eligible_rows") or 0)
        next_command = clean(route.get("next_command"))
        if eligible_rows <= 0 or not next_command:
            print(
                f"ERROR: route {route_name} is not eligible for project {self.project}.",
                file=sys.stderr,
            )
            reporting_gate = clean(route.get("reporting_gate"))
            if reporting_gate:
                print(f"Reporting gate: {reporting_gate}", file=sys.stderr)
            return False
        issue_codes = clean(route.get("route_issue_codes"))
        if issue_codes and os.environ.get("METAGENOME_ACCEPT_ROUTE_WARNINGS") != "yes":
            print(
                f"ERROR: route {route_name} has unresolved readiness gate(s): {issue_codes}.",
                file=sys.stderr,
            )
            print(
                "Set METAGENOME_ACCEPT_ROUTE_WARNINGS=yes only after reviewing the readiness report "
                "and documenting the manual decision.",
                file=sys.stderr,
            )
            issue_messages = clean(route.get("route_issue_messages"))
            if issue_messages:
                print(f"Route gate detail: {issue_messages}", file=sys.stderr)
            return False
        return True

    def taxprofiler_command(self) -> str:
        return (
            "bash 09_scripts/run_taxprofiler.sh "
            f"--samplesheet {display_path(self.output_paths()['taxprofiler'])} "
            f"--databases {display_path(self.taxprofiler_database_sheet())} "
            f"--outdir 07_results/{self.project}/taxprofiler/pilot_001 "
            "--pipeline-version 2.0.0 -- --run_kraken2 --run_bracken"
        )

    def mag_command(self) -> str:
        return (
            "bash 09_scripts/run_mag.sh "
            f"--samplesheet {display_path(self.output_paths()['mag'])} "
            f"--outdir 07_results/{self.project}/mag/run_001"
        )

    def ampliseq_command(self) -> str:
        project_command = ROOT_DIR / "06_runs" / self.project / "commands" / "30_ampliseq_run.sh"
        if project_command.exists():
            return f"bash {display_path(project_command)}"
        return (
            "bash 09_scripts/run_ampliseq.sh "
            f"--samplesheet {display_path(self.output_paths()['ampliseq'])} "
            f"--metadata 01_metadata/{self.project}/ampliseq_metadata.tsv "
            "--fw-primer <FW_PRIMER> --rv-primer <RV_PRIMER> "
            f"--outdir 07_results/{self.project}/ampliseq/run_001"
        )

    def funcscan_command(self) -> str:
        return (
            "bash 09_scripts/run_funcscan.sh "
            f"--input {display_path(self.output_paths()['funcscan'])} "
            f"--outdir 07_results/{self.project}/funcscan/run_001"
        )

    def write_reports(self) -> None:
        self.outdir.mkdir(parents=True, exist_ok=True)
        self.write_issues_tsv()
        self.write_routes_tsv()
        self.write_json()
        self.write_markdown()

    def write_issues_tsv(self) -> None:
        path = self.outdir / "readiness_issues.tsv"
        with path.open("w", newline="") as handle:
            fieldnames = ["severity", "code", "line", "sample", "route", "message"]
            writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
            writer.writeheader()
            for issue in sorted(self.issues, key=lambda item: (ISSUE_RANK.get(str(item["severity"]), 9), str(item["code"]), str(item["sample"]))):
                writer.writerow(issue)

    def write_routes_tsv(self) -> None:
        path = self.outdir / "route_recommendations.tsv"
        with path.open("w", newline="") as handle:
            fieldnames = [
                "route",
                "eligible_rows",
                "samplesheet",
                "database_decision",
                "route_issue_codes",
                "route_issue_messages",
                "next_command",
                "assertion_command",
                "assertion_output",
                "reporting_gate",
            ]
            writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
            writer.writeheader()
            writer.writerows(self.routes())

    def summary_payload(self) -> dict[str, object]:
        return {
            "project": self.project,
            "timestamp_utc": self.timestamp,
            "status": self.status(),
            "metadata": str(self.metadata),
            "report_dir": str(self.outdir),
            "row_count": len(self.rows),
            "issues": self.issues,
            "routes": self.routes(),
            "generated_samplesheets": self.generated,
            "workspace_usage_gb": workspace_usage_gb(),
            "max_workspace_gb": self.max_workspace_gb,
        }

    def write_json(self) -> None:
        (self.outdir / "readiness_summary.json").write_text(
            json.dumps(self.summary_payload(), indent=2) + "\n",
            encoding="utf-8",
        )

    def write_markdown(self) -> None:
        lines = [
            f"# Project Readiness Report: {self.project}",
            "",
            f"Status: `{self.status()}`",
            "",
            f"Metadata: `{self.metadata}`",
            f"Rows audited: `{len(self.rows)}`",
            f"Generated samplesheets: `{len(self.generated)}`",
            "",
            "## Route Summary",
            "",
            "| Route | Eligible Rows | Samplesheet | Database decision | Route gates | Assertion output |",
            "| --- | ---: | --- | --- | --- | --- |",
        ]
        for route in self.routes():
            issue_codes = str(route.get("route_issue_codes") or "")
            route_gates = f"`{issue_codes}`" if issue_codes else ""
            database_decision = str(route.get("database_decision") or "")
            if len(database_decision) > 220:
                database_decision = database_decision[:217] + "..."
            database_decision = database_decision.replace("|", "/")
            lines.append(
                f"| {route['route']} | {route['eligible_rows']} | "
                f"`{display_path(Path(str(route['samplesheet'])))}` | {database_decision} | {route_gates} | `{route.get('assertion_output', '')}` |"
            )
        lines.extend(["", "## Issues", ""])
        if self.issues:
            lines.append("| Severity | Code | Sample | Route | Message |")
            lines.append("| --- | --- | --- | --- | --- |")
            for issue in sorted(self.issues, key=lambda item: (ISSUE_RANK.get(str(item["severity"]), 9), str(item["code"]), str(item["sample"]))):
                lines.append(
                    f"| {issue['severity']} | `{issue['code']}` | {issue['sample']} | {issue['route']} | {issue['message']} |"
                )
        else:
            lines.append("No issues found.")
        lines.extend(["", "## Next Commands", ""])
        for route in self.routes():
            if int(route["eligible_rows"]) <= 0:
                continue
            lines.append(f"### {route['route']}")
            lines.append("")
            issue_codes = str(route.get("route_issue_codes") or "")
            issue_messages = str(route.get("route_issue_messages") or "")
            if issue_codes:
                lines.append(f"Route gate(s): `{issue_codes}`")
                if issue_messages:
                    lines.append("")
                    lines.append(issue_messages)
                lines.append("")
            lines.append("```bash")
            lines.append(str(route["next_command"]))
            lines.append("```")
            lines.append("")
            assertion_command = str(route.get("assertion_command") or "")
            if assertion_command:
                lines.append("After the run completes, assert route-specific output/provenance:")
                lines.append("")
                lines.append("```bash")
                lines.append(assertion_command)
                lines.append("```")
                lines.append("")
            assertion_output = str(route.get("assertion_output") or "")
            if assertion_output:
                lines.append(f"Expected assertion output: `{assertion_output}`")
                lines.append("")
            reporting_gate = str(route.get("reporting_gate") or "")
            if reporting_gate:
                lines.append(f"Reporting gate: {reporting_gate}")
                lines.append("")
        if not any(int(route["eligible_rows"]) > 0 for route in self.routes()):
            lines.append("No route has valid inputs yet.")
            lines.append("")
        lines.extend(
            [
                "## Notes",
                "",
                "This audit does not launch analyses, download production databases, or modify raw data.",
                "A `WARN` status means inputs are structurally usable but need a manual gate before analysis.",
            ]
        )
        (self.outdir / "readiness_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_accessions(samples: list[str]) -> dict[int, str]:
    seen: dict[str, int] = defaultdict(int)
    totals = Counter(samples)
    accessions: dict[int, str] = {}
    for idx, sample in enumerate(samples):
        seen[sample] += 1
        accessions[idx] = sample if totals[sample] == 1 else f"{sample}_run{seen[sample]}"
    return accessions


def main() -> int:
    args = parse_args()
    if args.list_projects:
        rows = discover_projects()
        if args.json:
            print(json.dumps({"projects": rows}, indent=2))
            return 0
        return print_project_list(rows)
    if not args.project:
        print("ERROR: --project is required unless --list-projects is used.", file=sys.stderr)
        return 2

    metadata = resolve_path(args.metadata) if args.metadata else ROOT_DIR / "01_metadata" / args.project / "master_metadata.csv"
    outdir = resolve_path(args.outdir) if args.outdir else ROOT_DIR / "08_reports" / "project_readiness" / args.project
    samplesheet_root = resolve_path(args.samplesheet_root)
    audit = Audit(args.project, metadata, outdir, samplesheet_root, args.max_workspace_gb)
    audit.validate_metadata()
    if args.write_samplesheets:
        audit.preflight_samplesheet_writes(args.force)
        audit.write_samplesheets()
    audit.write_reports()
    route_assertion_ok = True
    if args.assert_route:
        route_assertion_ok = audit.assert_route_ready(args.assert_route)

    if args.json:
        print((audit.outdir / "readiness_summary.json").read_text(encoding="utf-8"), end="")
        return 1 if audit.status() == "FAIL" or not route_assertion_ok else 0

    if not route_assertion_ok:
        return 1

    print(f"Project: {args.project}")
    print(f"Status: {audit.status()}")
    print(f"Report: {audit.outdir / 'readiness_report.md'}")
    if audit.generated:
        print("Generated samplesheets:")
        for path in audit.generated:
            print(f"  {path}")
    return 1 if audit.status() == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())

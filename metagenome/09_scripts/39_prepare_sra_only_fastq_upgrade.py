#!/usr/bin/env python3
"""Plan and record SRA-only FASTQ conversion for a publication upgrade.

This helper is intentionally small: it queries NCBI RunInfo for already chosen
SRA accessions, records size/source provenance, writes a conversion command
stub that uses a workspace-local SRA Toolkit environment, and can append the
converted FASTQ paths to an existing nf-core/taxprofiler samplesheet.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MAX_WORKSPACE_GB = 500
RUNINFO_FIELDS = [
    "Run",
    "ReleaseDate",
    "LoadDate",
    "spots",
    "bases",
    "spots_with_mates",
    "avgLength",
    "size_MB",
    "download_path",
    "Experiment",
    "LibraryName",
    "LibraryStrategy",
    "LibrarySelection",
    "LibrarySource",
    "LibraryLayout",
    "Platform",
    "Model",
    "SRAStudy",
    "BioProject",
    "Sample",
    "BioSample",
    "TaxID",
    "ScientificName",
    "SampleName",
    "CenterName",
    "Consent",
    "RunHash",
    "ReadHash",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Query NCBI RunInfo for SRA-only runs, write conversion provenance, "
            "and optionally generate an all-run taxprofiler samplesheet."
        )
    )
    parser.add_argument("--project-id", required=True, help="Publication reproduction project id.")
    parser.add_argument(
        "--excluded-runs",
        type=Path,
        help="TSV containing run_accession rows; defaults to the project excluded_runs.tsv.",
    )
    parser.add_argument(
        "--base-samplesheet",
        type=Path,
        help="Existing taxprofiler samplesheet to append converted SRA runs to.",
    )
    parser.add_argument(
        "--base-metadata",
        type=Path,
        help="Existing taxprofiler metadata TSV to append converted SRA runs to.",
    )
    parser.add_argument(
        "--ena-run-table",
        type=Path,
        help="Existing enriched ENA run table used for SRA-only metadata fields.",
    )
    parser.add_argument(
        "--metadata-dir",
        type=Path,
        help="Project metadata directory; defaults to 01_metadata/_publication_reproduction/<project>.",
    )
    parser.add_argument(
        "--samplesheet-output",
        type=Path,
        help="Output all-run taxprofiler samplesheet.",
    )
    parser.add_argument("--metadata-output", type=Path, help="Output all-run taxprofiler metadata TSV.")
    parser.add_argument(
        "--runinfo-output",
        type=Path,
        help="Output TSV for selected NCBI RunInfo rows.",
    )
    parser.add_argument("--plan-output", type=Path, help="Output Markdown conversion plan.")
    parser.add_argument(
        "--conversion-command",
        type=Path,
        help="Output Bash command that converts SRA accessions to gzipped paired FASTQ.",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        help="FASTQ input directory; defaults to 07_results/_publication_reproduction/<project>/input.",
    )
    parser.add_argument(
        "--sra-env",
        type=Path,
        default=ROOT / "04_workflows" / "sra_tools_env",
        help="Workspace-local conda env containing prefetch, fasterq-dump, and pigz.",
    )
    parser.add_argument(
        "--run-label",
        default="run_003_all39_sra_lite",
        help="Label used in generated command/report paths.",
    )
    parser.add_argument("--samplesheet-platform", default="ILLUMINA", help="Platform value for taxprofiler samplesheet rows.")
    parser.add_argument("--jobs", type=int, default=4, help="Default parallel SRA conversion jobs in generated command.")
    parser.add_argument("--threads-per-run", type=int, default=4, help="Default fasterq-dump/pigz threads per run.")
    parser.add_argument("--max-run-size", default="5G", help="prefetch --max-size value in generated command.")
    parser.add_argument("--max-workspace-gb", type=int, default=DEFAULT_MAX_WORKSPACE_GB, help="Workspace soft cap in GB.")
    parser.add_argument("--require-fastq", action="store_true", help="Require appended FASTQ files to exist and be non-empty.")
    parser.add_argument("--force", action="store_true", help="Overwrite generated files.")
    parser.add_argument("--json", action="store_true", help="Print JSON summary.")
    return parser.parse_args()


def workspace_usage_gb(path: Path) -> float:
    total = 0
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [name for name in dirnames if name not in {".git", ".nextflow"}]
        for filename in filenames:
            file_path = Path(dirpath) / filename
            try:
                total += file_path.lstat().st_size
            except OSError:
                continue
    return total / (1024**3)


def default_paths(project: str, args: argparse.Namespace) -> dict[str, Path]:
    def rooted(path: Path | None, default: Path) -> Path:
        selected = path or default
        return selected if selected.is_absolute() else ROOT / selected

    metadata_dir = rooted(args.metadata_dir, ROOT / "01_metadata" / "_publication_reproduction" / project)
    sheet_dir = ROOT / "02_samplesheets" / "_publication_reproduction" / project
    run_dir = ROOT / "06_runs" / "_publication_reproduction" / project / "taxprofiler"
    report_dir = ROOT / "08_reports" / "publication_reproduction" / project
    input_dir = rooted(args.input_dir, ROOT / "07_results" / "_publication_reproduction" / project / "input")
    return {
        "metadata_dir": metadata_dir,
        "excluded_runs": rooted(args.excluded_runs, metadata_dir / "excluded_runs.tsv"),
        "base_samplesheet": rooted(args.base_samplesheet, sheet_dir / "taxprofiler_samplesheet.csv"),
        "base_metadata": rooted(args.base_metadata, metadata_dir / "taxprofiler_metadata.tsv"),
        "ena_run_table": rooted(args.ena_run_table, metadata_dir / "ena_run_table.tsv"),
        "samplesheet_output": rooted(args.samplesheet_output, sheet_dir / "taxprofiler_samplesheet_all39_sra_lite.csv"),
        "metadata_output": rooted(args.metadata_output, metadata_dir / "taxprofiler_metadata_all39_sra_lite.tsv"),
        "runinfo_output": rooted(args.runinfo_output, metadata_dir / "sra_only_runinfo.tsv"),
        "plan_output": rooted(args.plan_output, report_dir / "sra_only_all39_conversion_plan.md"),
        "conversion_command": rooted(args.conversion_command, run_dir / "prepare_sra_only_fastqs_command.sh"),
        "input_dir": input_dir,
        "run_dir": run_dir,
        "report_dir": report_dir,
    }


def read_excluded_runs(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"Excluded-run TSV does not exist: {path}")
    with path.open(newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    if not rows:
        raise SystemExit(f"No excluded-run rows found: {path}")
    missing = [idx + 2 for idx, row in enumerate(rows) if not row.get("run_accession")]
    if missing:
        raise SystemExit(f"Missing run_accession in {path} rows: {missing}")
    return rows


def fetch_runinfo(accessions: list[str]) -> list[dict[str, str]]:
    url = "https://trace.ncbi.nlm.nih.gov/Traces/sra-db-be/runinfo?" + urllib.parse.urlencode(
        {"acc": ",".join(accessions)}
    )
    with urllib.request.urlopen(url, timeout=120) as response:
        text = response.read().decode()
    rows = list(csv.DictReader(text.splitlines()))
    found = {row.get("Run", "") for row in rows}
    missing = sorted(set(accessions) - found)
    if missing:
        raise SystemExit("NCBI RunInfo did not return accessions: " + ", ".join(missing))
    return sorted(rows, key=lambda row: row.get("Run", ""))


def merge_runinfo(runinfo_rows: list[dict[str, str]], excluded_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    excluded_by_run = {row["run_accession"]: row for row in excluded_rows}
    merged: list[dict[str, str]] = []
    for row in runinfo_rows:
        run = row["Run"]
        excluded = excluded_by_run.get(run, {})
        merged_row = {
            "run_accession": run,
            "sample_accession": excluded.get("sample_accession", ""),
            "sample_alias": excluded.get("sample_alias", ""),
            "host_subject_id": excluded.get("host_subject_id", ""),
            "group": excluded.get("group", ""),
            "reason_previously_excluded": excluded.get("reason", ""),
            "alternate_source": excluded.get("alternate_source", ""),
        }
        for field in RUNINFO_FIELDS:
            merged_row[field] = row.get(field, "")
        merged.append(merged_row)
    return merged


def validate_runinfo(rows: list[dict[str, str]]) -> None:
    for row in rows:
        run = row["run_accession"]
        if row.get("LibraryStrategy") != "WGS":
            raise SystemExit(f"{run} is not WGS according to RunInfo: {row.get('LibraryStrategy')}")
        if row.get("LibrarySource") != "METAGENOMIC":
            raise SystemExit(f"{run} is not METAGENOMIC according to RunInfo: {row.get('LibrarySource')}")
        if row.get("LibraryLayout") != "PAIRED":
            raise SystemExit(f"{run} is not PAIRED according to RunInfo: {row.get('LibraryLayout')}")
        if row.get("Consent") != "public":
            raise SystemExit(f"{run} is not public according to RunInfo: {row.get('Consent')}")
        if not row.get("download_path"):
            raise SystemExit(f"{run} has no RunInfo download_path")


def write_tsv(path: Path, rows: list[dict[str, str]], fields: list[str], force: bool) -> None:
    if path.exists() and not force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"Base samplesheet does not exist: {path}")
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def read_tsv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"Required TSV does not exist: {path}")
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_all_samplesheet(path: Path, base_rows: list[dict[str, str]], sra_rows: list[dict[str, str]], args: argparse.Namespace, input_dir: Path) -> None:
    if path.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {path}")
    fields = ["sample", "run_accession", "instrument_platform", "fastq_1", "fastq_2", "fasta"]
    existing_runs = {row.get("run_accession", row.get("sample", "")) for row in base_rows}
    rows = list(base_rows)
    for row in sra_rows:
        run = row["run_accession"]
        if run in existing_runs:
            raise SystemExit(f"SRA-only run already exists in base samplesheet: {run}")
        fastq_1 = (input_dir / f"{run}_1.fastq.gz").resolve()
        fastq_2 = (input_dir / f"{run}_2.fastq.gz").resolve()
        if args.require_fastq:
            for fastq in [fastq_1, fastq_2]:
                if not fastq.exists() or fastq.stat().st_size == 0:
                    raise SystemExit(f"Required converted FASTQ is missing or empty: {fastq}")
        rows.append(
            {
                "sample": run,
                "run_accession": run,
                "instrument_platform": args.samplesheet_platform,
                "fastq_1": str(fastq_1),
                "fastq_2": str(fastq_2),
                "fasta": "",
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_all_metadata(path: Path, base_rows: list[dict[str, str]], sra_rows: list[dict[str, str]], ena_rows: list[dict[str, str]], force: bool) -> None:
    if path.exists() and not force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {path}")
    fields = [
        "sampleID",
        "group",
        "sample_alias",
        "sample_accession",
        "secondary_sample_accession",
        "host_subject_id",
        "grouping_attribute",
        "grouping_value",
        "host_disease",
        "host_diet",
        "host_age",
        "host_sex",
        "collection_date",
        "publication_id",
        "doi",
        "bioproject",
    ]
    existing_runs = {row.get("sampleID", "") for row in base_rows}
    ena_by_run = {row.get("run_accession", ""): row for row in ena_rows}
    rows = list(base_rows)
    for row in sra_rows:
        run = row["run_accession"]
        if run in existing_runs:
            raise SystemExit(f"SRA-only run already exists in base metadata: {run}")
        ena = ena_by_run.get(run, {})
        rows.append(
            {
                "sampleID": run,
                "group": row.get("group", ""),
                "sample_alias": row.get("sample_alias", "") or ena.get("sample_alias", ""),
                "sample_accession": row.get("sample_accession", "") or ena.get("sample_accession", ""),
                "secondary_sample_accession": ena.get("secondary_sample_accession", ""),
                "host_subject_id": row.get("host_subject_id", "") or ena.get("host_subject_id", ""),
                "grouping_attribute": ena.get("grouping_attribute", "host_disease"),
                "grouping_value": ena.get("grouping_value", ""),
                "host_disease": ena.get("host_disease", ""),
                "host_diet": ena.get("host_diet", ""),
                "host_age": ena.get("host_age", ""),
                "host_sex": ena.get("host_sex", ""),
                "collection_date": ena.get("collection_date", "") or ena.get("biosample_collection_date", ""),
                "publication_id": base_rows[0].get("publication_id", "") if base_rows else "",
                "doi": base_rows[0].get("doi", "") if base_rows else "",
                "bioproject": row.get("BioProject", "") or (base_rows[0].get("bioproject", "") if base_rows else ""),
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter="\t", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def size_mb_total(rows: list[dict[str, str]]) -> int:
    total = 0
    for row in rows:
        try:
            total += int(row.get("size_MB", "") or row.get("size_mb", "") or row.get("size_MB".replace("_", ""), "") or 0)
        except ValueError:
            continue
    return total


def write_plan(path: Path, rows: list[dict[str, str]], paths: dict[str, Path], args: argparse.Namespace, force: bool) -> None:
    if path.exists() and not force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    total_mb = size_mb_total(rows)
    projected_scratch_gb = max(1.0, (total_mb / 1024) * 8)
    lines = [
        f"# SRA-only all-run upgrade plan - {args.project_id}",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Decision",
        "",
        "Selected upgrade: convert the 10 previously excluded public SRA-only stool WGS runs and append them to the completed 29-run taxprofiler record.",
        "",
        "This is a bounded non-duplicate upgrade: it changes sample inclusion only and does not add a new taxonomy database or new analysis framework.",
        "",
        "## Source and size",
        "",
        f"- NCBI RunInfo endpoint: `https://trace.ncbi.nlm.nih.gov/Traces/sra-db-be/runinfo?acc={','.join(row['run_accession'] for row in rows)}`",
        f"- RunInfo TSV: `{paths['runinfo_output']}`",
        f"- SRA object count: `{len(rows)}`",
        f"- Total SRA Lite size estimate: `{total_mb}` MB",
        f"- Conservative FASTQ/scratch planning estimate: `{projected_scratch_gb:.2f}` GB",
        f"- Converted FASTQ target: `{paths['input_dir']}`",
        f"- All-run samplesheet: `{paths['samplesheet_output']}`",
        f"- All-run metadata: `{paths['metadata_output']}`",
        "",
        "## Runs",
        "",
        "| run | group | sample_alias | BioSample | size_MB | download_path |",
        "| --- | --- | --- | --- | ---: | --- |",
    ]
    for row in rows:
        lines.append(
            "| {run} | {group} | {alias} | {biosample} | {size} | {url} |".format(
                run=row["run_accession"],
                group=row.get("group", ""),
                alias=row.get("sample_alias", ""),
                biosample=row.get("BioSample", ""),
                size=row.get("size_MB", ""),
                url=row.get("download_path", ""),
            )
        )
    lines.extend(
        [
            "",
            "## Tool decision",
            "",
            f"- Required tool: SRA Toolkit via workspace-local conda env `{args.sra_env}`.",
            "- Biological reason: these runs have no direct ENA FASTQ URLs, but they are part of the same public BioProject and carry the same stool WGS biological claim context.",
            "- Interpreted output: nf-core/taxprofiler Kraken2/Bracken phylum profiles from all 39 public stool WGS runs.",
            "- Database/version: reuse the existing PlusPF-16 Kraken2/Bracken database used by run_001 to keep the upgrade focused on sample inclusion.",
            "- Limitation: NCBI marks these as SRA Lite objects, so quality-score representation may differ from submitted FASTQ; report this separately from biological interpretation.",
            "- License/reuse: RunInfo marks all selected runs as public; cite the BioProject/publication and NCBI SRA in downstream reports.",
            "",
            "## Next commands",
            "",
            "```bash",
            f"bash {paths['conversion_command']}",
            "```",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def write_conversion_command(path: Path, rows: list[dict[str, str]], paths: dict[str, Path], args: argparse.Namespace, force: bool) -> None:
    if path.exists() and not force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    runinfo_rel = paths["runinfo_output"].relative_to(ROOT)
    input_rel = paths["input_dir"].relative_to(ROOT)
    samplesheet_rel = paths["samplesheet_output"].relative_to(ROOT)
    scratch_rel = Path("07_results") / "_publication_reproduction" / args.project_id / "sra_scratch"
    command = f"""#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${{BASH_SOURCE[0]}}")/../../../.." && pwd)"
cd "$ROOT_DIR"

SRA_ENV="${{SRA_ENV:-$ROOT_DIR/{args.sra_env.relative_to(ROOT)}}}"
RUNINFO="$ROOT_DIR/{runinfo_rel}"
INPUT_DIR="$ROOT_DIR/{input_rel}"
SCRATCH_DIR="${{SCRATCH_DIR:-$ROOT_DIR/{scratch_rel}}}"
JOBS="${{JOBS:-{args.jobs}}}"
THREADS_PER_RUN="${{THREADS_PER_RUN:-{args.threads_per_run}}}"
MAX_SIZE="${{MAX_SIZE:-{args.max_run_size}}}"

if [[ ! -x "$SRA_ENV/bin/prefetch" || ! -x "$SRA_ENV/bin/fasterq-dump" || ! -x "$SRA_ENV/bin/pigz" ]]; then
  echo "Missing SRA Toolkit env. Create it first, for example:" >&2
  echo "mamba create -y -p 04_workflows/sra_tools_env -c conda-forge -c bioconda sra-tools pigz" >&2
  exit 1
fi
if [[ ! -s "$RUNINFO" ]]; then
  echo "RunInfo TSV missing or empty: $RUNINFO" >&2
  exit 1
fi

mkdir -p "$INPUT_DIR" "$SCRATCH_DIR/sra" "$SCRATCH_DIR/fastq" "$SCRATCH_DIR/tmp"

process_one() {{
  local run="$1"
  local out1="$INPUT_DIR/${{run}}_1.fastq.gz"
  local out2="$INPUT_DIR/${{run}}_2.fastq.gz"
  local dump_dir="$SCRATCH_DIR/fastq/$run"
  local tmp_dir="$SCRATCH_DIR/tmp/$run"
  if [[ -s "$out1" && -s "$out2" ]]; then
    return 0
  fi
  rm -rf "$dump_dir" "$tmp_dir"
  mkdir -p "$dump_dir" "$tmp_dir"
  "$SRA_ENV/bin/prefetch" "$run" --output-directory "$SCRATCH_DIR/sra" --max-size "$MAX_SIZE"
  local sra_file=""
  for candidate in "$SCRATCH_DIR/sra/$run/$run.sra" "$SCRATCH_DIR/sra/$run.sra"; do
    if [[ -s "$candidate" ]]; then
      sra_file="$candidate"
      break
    fi
  done
  if [[ -z "$sra_file" ]]; then
    sra_file="$(find "$SCRATCH_DIR/sra" -path "*$run*" -type f \\( -name '*.sra' -o -name '*.sralite' -o -name '*.sralite.*' \\) | head -n 1)"
  fi
  if [[ -z "$sra_file" || ! -s "$sra_file" ]]; then
    echo "No downloaded SRA file found for $run under $SCRATCH_DIR/sra" >&2
    exit 1
  fi
  "$SRA_ENV/bin/fasterq-dump" "$sra_file" --split-files --threads "$THREADS_PER_RUN" --outdir "$dump_dir" --temp "$tmp_dir"
  local fq1 fq2
  fq1="$(find "$dump_dir" -maxdepth 1 -type f -name '*_1.fastq' | head -n 1)"
  fq2="$(find "$dump_dir" -maxdepth 1 -type f -name '*_2.fastq' | head -n 1)"
  if [[ -z "$fq1" || -z "$fq2" ]]; then
    echo "fasterq-dump did not create paired FASTQs for $run" >&2
    exit 1
  fi
  if [[ "$fq1" != "$dump_dir/${{run}}_1.fastq" ]]; then
    mv "$fq1" "$dump_dir/${{run}}_1.fastq"
  fi
  if [[ "$fq2" != "$dump_dir/${{run}}_2.fastq" ]]; then
    mv "$fq2" "$dump_dir/${{run}}_2.fastq"
  fi
  "$SRA_ENV/bin/pigz" -p "$THREADS_PER_RUN" -f "$dump_dir/${{run}}_1.fastq" "$dump_dir/${{run}}_2.fastq"
  mv "$dump_dir/${{run}}_1.fastq.gz" "$out1"
  mv "$dump_dir/${{run}}_2.fastq.gz" "$out2"
  gzip -t "$out1" "$out2"
}}
export -f process_one
export SRA_ENV INPUT_DIR SCRATCH_DIR THREADS_PER_RUN MAX_SIZE

if command -v parallel >/dev/null 2>&1; then
  tail -n +2 "$RUNINFO" | cut -f1 | parallel -j "$JOBS" --halt soon,fail=1 process_one {{}}
else
  while IFS=$'\\t' read -r run _; do
    process_one "$run"
  done < <(tail -n +2 "$RUNINFO")
fi

SHA_OUT="$ROOT_DIR/07_results/_publication_reproduction/{args.project_id}/sra_converted_fastq_sha256.tsv"
{{
  printf "run_accession\\tpath\\tsha256\\tbytes\\n"
  while IFS=$'\\t' read -r run _; do
    for path in "$INPUT_DIR/${{run}}_1.fastq.gz" "$INPUT_DIR/${{run}}_2.fastq.gz"; do
      sum="$(sha256sum "$path" | awk '{{print $1}}')"
      bytes="$(stat -c '%s' "$path")"
      printf "%s\\t%s\\t%s\\t%s\\n" "$run" "$path" "$sum" "$bytes"
    done
  done < <(tail -n +2 "$RUNINFO")
}} > "$SHA_OUT"

python3 09_scripts/39_prepare_sra_only_fastq_upgrade.py \\
  --project-id {args.project_id} \\
  --force \\
  --require-fastq \\
  --samplesheet-output {samplesheet_rel}
"""
    path.write_text(command)
    path.chmod(0o755)


def main() -> int:
    args = parse_args()
    if args.jobs < 1:
        raise SystemExit("--jobs must be at least 1")
    if args.threads_per_run < 1:
        raise SystemExit("--threads-per-run must be at least 1")
    usage_gb = workspace_usage_gb(ROOT)
    if usage_gb >= args.max_workspace_gb:
        raise SystemExit(f"Workspace usage {usage_gb:.1f} GB is at or above cap {args.max_workspace_gb} GB")
    paths = default_paths(args.project_id, args)
    excluded_rows = read_excluded_runs(paths["excluded_runs"])
    accessions = [row["run_accession"] for row in excluded_rows]
    runinfo_rows = fetch_runinfo(accessions)
    merged_rows = merge_runinfo(runinfo_rows, excluded_rows)
    validate_runinfo(merged_rows)

    fields = [
        "run_accession",
        "sample_accession",
        "sample_alias",
        "host_subject_id",
        "group",
        "reason_previously_excluded",
        "alternate_source",
        *RUNINFO_FIELDS,
    ]
    write_tsv(paths["runinfo_output"], merged_rows, fields, args.force)
    base_rows = read_csv(paths["base_samplesheet"])
    base_metadata_rows = read_tsv(paths["base_metadata"])
    ena_rows = read_tsv(paths["ena_run_table"])
    write_all_samplesheet(paths["samplesheet_output"], base_rows, merged_rows, args, paths["input_dir"])
    write_all_metadata(paths["metadata_output"], base_metadata_rows, merged_rows, ena_rows, args.force)
    write_plan(paths["plan_output"], merged_rows, paths, args, args.force)
    write_conversion_command(paths["conversion_command"], merged_rows, paths, args, args.force)

    summary = {
        "status": "READY" if not args.require_fastq else "READY_WITH_FASTQ",
        "project_id": args.project_id,
        "sra_run_count": len(merged_rows),
        "base_samplesheet_rows": len(base_rows),
        "all_samplesheet_rows": len(base_rows) + len(merged_rows),
        "base_metadata_rows": len(base_metadata_rows),
        "all_metadata_rows": len(base_metadata_rows) + len(merged_rows),
        "total_sra_lite_size_mb": size_mb_total(merged_rows),
        "runinfo_output": str(paths["runinfo_output"]),
        "plan_output": str(paths["plan_output"]),
        "conversion_command": str(paths["conversion_command"]),
        "samplesheet_output": str(paths["samplesheet_output"]),
        "metadata_output": str(paths["metadata_output"]),
    }
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"Prepared SRA-only upgrade plan for {args.project_id}: {len(merged_rows)} runs")
        print(f"RunInfo: {paths['runinfo_output']}")
        print(f"Plan: {paths['plan_output']}")
        print(f"Conversion command: {paths['conversion_command']}")
        print(f"All-run samplesheet: {paths['samplesheet_output']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

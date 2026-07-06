#!/usr/bin/env python3
"""Stage ENA/SRA amplicon reads for a bounded publication reproduction."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "01_metadata" / "_publication_reproduction" / "publication_reproduction_registry.tsv"
MAX_WORKSPACE_GB = 500


ENA_FIELDS = [
    "query_accession",
    "run_accession",
    "sample_accession",
    "secondary_sample_accession",
    "experiment_accession",
    "study_accession",
    "fastq_ftp",
    "fastq_bytes",
    "library_strategy",
    "library_source",
    "library_layout",
    "instrument_platform",
    "instrument_model",
    "scientific_name",
    "sample_alias",
    "sample_title",
    "sample_description",
    "library_name",
    "experiment_title",
    "collection_date",
    "host",
    "host_body_site",
    "description",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch ENA run metadata, optionally download bounded FASTQ files, and write "
            "nf-core/ampliseq samplesheets for a publication reproduction."
        )
    )
    parser.add_argument("--publication-id", required=True, help="Registry publication_id.")
    parser.add_argument("--bioproject", required=True, help="BioProject/ENA accession, or comma-separated accessions.")
    parser.add_argument("--project-id", required=True, help="Workspace project/reproduction id.")
    parser.add_argument(
        "--group-map",
        required=True,
        help="Comma-separated sample_alias prefix map, e.g. con:control,ETR:rosacea,PPR:rosacea.",
    )
    parser.add_argument("--doi", default="", help="Publication DOI for provenance.")
    parser.add_argument("--paper-title", default="", help="Publication title for provenance.")
    parser.add_argument("--host", default="", help="Host label for master metadata.")
    parser.add_argument("--source", default="", help="Sample source label for master metadata.")
    parser.add_argument("--input-type", default="amplicon", help="Input type recorded in master metadata.")
    parser.add_argument("--pipeline-version", default="2.17.0", help="nf-core/ampliseq release for next_command.sh.")
    parser.add_argument("--fw-primer", default="", help="Forward primer for next_command.sh.")
    parser.add_argument("--rv-primer", default="", help="Reverse primer for next_command.sh.")
    parser.add_argument("--single-end", action="store_true", help="Force single-end samplesheet and --single_end.")
    parser.add_argument(
        "--include-label-prefixes",
        default="",
        help="Comma-separated grouping-label prefixes to keep after fetching ENA metadata.",
    )
    parser.add_argument(
        "--include-labels",
        default="",
        help="Comma-separated exact grouping labels to keep after fetching ENA metadata.",
    )
    parser.add_argument("--skip-cutadapt", action="store_true", help="Use --skip-cutadapt in next_command.sh.")
    parser.add_argument("--download", action="store_true", help="Download FASTQ files.")
    parser.add_argument("--redownload", action="store_true", help="Redownload existing FASTQ files.")
    parser.add_argument("--force", action="store_true", help="Overwrite generated metadata/provenance files.")
    parser.add_argument("--max-download-gb", type=float, default=5.0, help="Refuse downloads above this estimate.")
    parser.add_argument("--max-workspace-gb", type=int, default=MAX_WORKSPACE_GB, help="Workspace soft cap in GB.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="Publication registry TSV.")
    return parser.parse_args()


def workspace_usage_gb(path: Path) -> int:
    total = 0
    for file_path in path.rglob("*"):
        if ".git" in file_path.parts or ".nextflow" in file_path.parts:
            continue
        if file_path.is_file() or file_path.is_symlink():
            try:
                total += file_path.lstat().st_size
            except OSError:
                pass
    return int(total / (1024**3))


def parse_group_map(value: str) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise SystemExit(f"Invalid group-map item, expected prefix:group: {item}")
        prefix, group = item.split(":", 1)
        prefix = prefix.strip()
        group = group.strip()
        if not prefix or not group:
            raise SystemExit(f"Invalid group-map item, expected non-empty prefix and group: {item}")
        pairs.append((prefix, group))
    if not pairs:
        raise SystemExit("--group-map must define at least one prefix:group pair")
    return sorted(pairs, key=lambda pair: len(pair[0]), reverse=True)


def group_for_alias(alias: str, group_map: list[tuple[str, str]]) -> str:
    for prefix, group in group_map:
        if alias.startswith(prefix):
            return group
    return "unmapped"


GROUP_LABEL_FIELDS = ("sample_alias", "library_name", "sample_title", "sample_description", "description", "run_accession")


def parse_prefixes(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def group_label(row: dict[str, str]) -> str:
    for field in GROUP_LABEL_FIELDS:
        value = row.get(field, "").strip()
        if value:
            return value
    return ""


def group_for_row(row: dict[str, str], group_map: list[tuple[str, str]]) -> tuple[str, str]:
    fallback = ""
    for field in GROUP_LABEL_FIELDS:
        value = row.get(field, "").strip()
        if not value:
            continue
        if not fallback:
            fallback = value
        group = group_for_alias(value, group_map)
        if group != "unmapped":
            return value, group
    return fallback, "unmapped"


def ena_filereport(accession: str) -> list[dict[str, str]]:
    ena_query_fields = [field for field in ENA_FIELDS if field != "query_accession"]
    url = "https://www.ebi.ac.uk/ena/portal/api/filereport?" + urllib.parse.urlencode(
        {
            "accession": accession,
            "result": "read_run",
            "fields": ",".join(ena_query_fields),
            "format": "tsv",
            "download": "false",
        }
    )
    with urllib.request.urlopen(url, timeout=90) as response:
        text = response.read().decode()
    rows = list(csv.DictReader(text.splitlines(), delimiter="\t"))
    if not rows:
        raise SystemExit(f"ENA returned no read_run rows for {accession}")
    for row in rows:
        row["query_accession"] = accession
    return rows


def fastq_urls(row: dict[str, str]) -> list[str]:
    urls = []
    for item in row.get("fastq_ftp", "").split(";"):
        item = item.strip()
        if not item:
            continue
        if item.startswith("http://") or item.startswith("https://") or item.startswith("ftp://"):
            urls.append(item)
        else:
            urls.append("https://" + item)
    return urls


def fastq_sizes(row: dict[str, str]) -> list[int]:
    sizes = []
    for item in row.get("fastq_bytes", "").split(";"):
        try:
            sizes.append(int(item))
        except ValueError:
            pass
    return sizes


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_file(url: str, dest: Path, redownload: bool) -> tuple[str, int, bool]:
    if dest.exists() and not redownload:
        return sha256(dest), dest.stat().st_size, False
    tmp = dest.with_suffix(dest.suffix + ".part")
    if tmp.exists():
        tmp.unlink()
    with urllib.request.urlopen(url, timeout=180) as response, tmp.open("wb") as handle:
        shutil.copyfileobj(response, handle)
    tmp.replace(dest)
    return sha256(dest), dest.stat().st_size, True


def write_rows(path: Path, rows: list[dict[str, str]], fields: list[str], delimiter: str, force: bool) -> None:
    if path.exists() and not force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)


def safe_rel(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT))


def main() -> int:
    args = parse_args()
    usage_gb = workspace_usage_gb(ROOT)
    if usage_gb >= args.max_workspace_gb:
        raise SystemExit(f"Workspace usage {usage_gb} GB is at or above cap {args.max_workspace_gb} GB")

    group_map = parse_group_map(args.group_map)
    accessions = parse_prefixes(args.bioproject)
    include_prefixes = parse_prefixes(args.include_label_prefixes)
    include_labels = set(parse_prefixes(args.include_labels))
    rows = [row for accession in accessions for row in ena_filereport(accession)]
    if include_labels:
        rows = [row for row in rows if group_label(row) in include_labels]
    if include_prefixes:
        rows = [row for row in rows if any(group_label(row).startswith(prefix) for prefix in include_prefixes)]
    if not rows:
        raise SystemExit("No ENA rows remain after applying accession and prefix filters")
    total_bytes = sum(sum(fastq_sizes(row)) for row in rows)
    total_gb = total_bytes / (1024**3)
    if args.download and total_gb > args.max_download_gb:
        raise SystemExit(f"Download estimate {total_gb:.3f} GB exceeds --max-download-gb {args.max_download_gb:.3f}")

    project = args.project_id
    meta_dir = ROOT / "01_metadata" / "_publication_reproduction" / project
    sheet_dir = ROOT / "02_samplesheets" / "_publication_reproduction" / project
    repro_dir = ROOT / "07_results" / "_publication_reproduction" / project
    input_dir = repro_dir / "input"
    run_dir = repro_dir / "ampliseq" / "run_001"
    run_record_dir = ROOT / "06_runs" / "_publication_reproduction" / project / "ampliseq"
    input_dir.mkdir(parents=True, exist_ok=True)
    meta_dir.mkdir(parents=True, exist_ok=True)
    sheet_dir.mkdir(parents=True, exist_ok=True)
    run_record_dir.mkdir(parents=True, exist_ok=True)

    download_records: list[dict[str, str]] = []
    master_rows: list[dict[str, str]] = []
    metadata_rows: list[dict[str, str]] = []
    samplesheet_rows: list[dict[str, str]] = []
    unmapped: list[str] = []
    layouts = sorted(set(row.get("library_layout", "") for row in rows))
    single_end = args.single_end or layouts == ["SINGLE"]

    for row in sorted(rows, key=lambda item: item.get("run_accession", "")):
        run = row["run_accession"]
        alias = row.get("sample_alias", "")
        label, group = group_for_row(row, group_map)
        if group == "unmapped":
            unmapped.append(label or run)
        urls = fastq_urls(row)
        if not urls:
            raise SystemExit(f"No FASTQ URL for run {run}")
        local_paths = []
        for index, url in enumerate(urls, start=1):
            suffix = "" if len(urls) == 1 else f"_{index}"
            dest = input_dir / f"{run}{suffix}.fastq.gz"
            record = {
                "run_accession": run,
                "sample_alias": alias,
                "url": url,
                "path": str(dest),
                "sha256": "",
                "bytes": "0",
                "downloaded": "false",
            }
            if args.download:
                digest, size, downloaded = download_file(url, dest, args.redownload)
                record.update(sha256=digest, bytes=str(size), downloaded=str(downloaded).lower())
            download_records.append(record)
            local_paths.append(dest)

        fastq_1 = local_paths[0].resolve()
        fastq_2 = "" if single_end or len(local_paths) == 1 else str(local_paths[1].resolve())
        samplesheet_rows.append({"sample": run, "fastq_1": str(fastq_1), "fastq_2": fastq_2, "run": run})
        master_rows.append(
            {
                "sample": run,
                "project": project,
                "input_type": args.input_type,
                "platform": row.get("instrument_platform", ""),
                "read1": str(fastq_1),
                "read2": fastq_2,
                "long_reads": "",
                "assembly": "",
                "bins": "",
                "host": args.host or row.get("host", ""),
                "group": group,
                "source": args.source,
                "collection_date": row.get("collection_date", ""),
                "notes": f"{args.paper_title}; DOI {args.doi}; BioProject {",".join(accessions)}; alias={alias}; group_label={label}; layout={row.get('library_layout','')}",
            }
        )
        metadata_rows.append(
            {
                "sampleID": run,
                "group": group,
                "sample_alias": alias,
                "group_label": label,
                "publication_id": args.publication_id,
                "doi": args.doi,
                "bioproject": ";".join(accessions),
            }
        )

    if unmapped:
        raise SystemExit("Unmapped sample_alias values: " + ", ".join(sorted(set(unmapped))))

    write_rows(meta_dir / "ena_run_table.tsv", rows, ENA_FIELDS, "\t", args.force)
    write_rows(
        meta_dir / "master_metadata.csv",
        master_rows,
        ["sample", "project", "input_type", "platform", "read1", "read2", "long_reads", "assembly", "bins", "host", "group", "source", "collection_date", "notes"],
        ",",
        args.force,
    )
    write_rows(
        meta_dir / "ampliseq_metadata.tsv",
        metadata_rows,
        ["sampleID", "group", "sample_alias", "group_label", "publication_id", "doi", "bioproject"],
        "\t",
        args.force,
    )
    write_rows(sheet_dir / "ampliseq_samplesheet.tsv", samplesheet_rows, ["sample", "fastq_1", "fastq_2", "run"], "\t", args.force)
    write_rows(
        repro_dir / "input_sha256.tsv",
        download_records,
        ["run_accession", "sample_alias", "url", "path", "sha256", "bytes", "downloaded"],
        "\t",
        args.force,
    )

    extra_args = ["--single_end"] if single_end else []
    if args.skip_cutadapt:
        primer_args = "--skip-cutadapt"
    else:
        if not args.fw_primer or not args.rv_primer:
            raise SystemExit("Provide --fw-primer and --rv-primer, or use --skip-cutadapt")
        primer_args = f"--fw-primer {args.fw_primer} --rv-primer {args.rv_primer}"
    extra = " ".join(extra_args + ["--decontam none"])
    command = (
        f"env NXF_VER=25.04.8 bash 09_scripts/run_ampliseq.sh "
        f"--samplesheet {safe_rel(sheet_dir / 'ampliseq_samplesheet.tsv')} "
        f"--metadata {safe_rel(meta_dir / 'ampliseq_metadata.tsv')} "
        f"--outdir {safe_rel(run_dir)} "
        f"--pipeline-version {args.pipeline_version} "
        f"{primer_args} -- {extra}"
    )
    command_path = run_record_dir / "run_001_command.sh"
    if command_path.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {command_path}")
    command_path.write_text("#!/usr/bin/env bash\nset -euo pipefail\n" + command + "\n")
    command_path.chmod(0o755)

    provenance = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "publication_id": args.publication_id,
        "project_id": project,
        "paper_title": args.paper_title,
        "doi": args.doi,
        "bioproject": ";".join(accessions),
        "run_count": len(rows),
        "estimated_fastq_bytes": total_bytes,
        "estimated_fastq_gb": round(total_gb, 6),
        "library_layouts": layouts,
        "single_end": single_end,
        "group_map": [{"prefix": prefix, "group": group} for prefix, group in group_map],
        "group_counts": {group: sum(1 for item in metadata_rows if item["group"] == group) for _, group in group_map},
        "query_accessions": accessions,
        "include_labels": sorted(include_labels),
        "include_label_prefixes": include_prefixes,
        "group_label_fields": list(GROUP_LABEL_FIELDS),
        "paths": {
            "metadata_dir": str(meta_dir),
            "samplesheet": str(sheet_dir / "ampliseq_samplesheet.tsv"),
            "input_dir": str(input_dir),
            "run_dir": str(run_dir),
            "command": str(command_path),
        },
        "downloaded": args.download,
        "workspace_usage_gb_before": usage_gb,
    }
    provenance_path = meta_dir / "preparation_provenance.json"
    if provenance_path.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {provenance_path}")
    provenance_path.write_text(json.dumps(provenance, indent=2) + "\n")

    print(json.dumps({"status": "PASS", "project_id": project, "run_count": len(rows), "downloaded": args.download, "command": str(command_path)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

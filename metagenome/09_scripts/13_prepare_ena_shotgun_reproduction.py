#!/usr/bin/env python3
"""Stage bounded ENA shotgun reads for a publication reproduction.

The script fetches ENA run metadata and NCBI BioSample attributes, validates
that public metadata can support grouping, optionally downloads FASTQ files,
and writes nf-core/taxprofiler inputs plus a reproducible run command.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MAX_WORKSPACE_GB = 500
DEFAULT_DB_SHEET_CANDIDATES = [
    ROOT / "03_databases" / "taxprofiler" / "pluspf_16_2026-02-26_storage_databases.csv",
    ROOT / "03_databases" / "taxprofiler" / "pluspf_16_2026-02-26_databases.csv",
]
DEFAULT_REGISTRY = ROOT / "01_metadata" / "_publication_reproduction" / "publication_reproduction_registry.tsv"

ENA_FIELDS = [
    "run_accession",
    "sample_accession",
    "secondary_sample_accession",
    "experiment_accession",
    "study_accession",
    "sample_alias",
    "experiment_alias",
    "library_name",
    "experiment_title",
    "library_strategy",
    "library_source",
    "library_layout",
    "instrument_platform",
    "instrument_model",
    "fastq_ftp",
    "fastq_bytes",
    "scientific_name",
    "sample_title",
    "sample_description",
    "host",
    "host_body_site",
    "collection_date",
    "description",
    "submitted_ftp",
    "submitted_bytes",
]


def default_database_sheet() -> Path:
    for candidate in DEFAULT_DB_SHEET_CANDIDATES:
        if candidate.exists():
            return candidate
    return DEFAULT_DB_SHEET_CANDIDATES[0]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch ENA/BioSample metadata, optionally download bounded WGS FASTQ files, "
            "and write nf-core/taxprofiler samplesheets for a publication reproduction."
        )
    )
    parser.add_argument("--publication-id", required=True, help="Registry publication_id.")
    parser.add_argument("--bioproject", required=True, help="BioProject/ENA accession.")
    parser.add_argument("--project-id", required=True, help="Workspace reproduction id.")
    parser.add_argument("--doi", required=True, help="Publication DOI.")
    parser.add_argument("--paper-title", required=True, help="Publication title.")
    parser.add_argument(
        "--group-attribute",
        default="host_disease",
        help="BioSample attribute used for group mapping, default: host_disease.",
    )
    parser.add_argument(
        "--group-map",
        required=True,
        help="Comma-separated case-insensitive substring map, e.g. 'mild cognitive impairment:mci,healthy:healthy_control'.",
    )
    parser.add_argument("--include-groups", default="", help="Optional comma-separated groups to keep after mapping.")
    parser.add_argument(
        "--include-runs",
        default="",
        help="Optional comma-separated ENA/SRA run accessions to keep before layout/source validation.",
    )
    parser.add_argument(
        "--exclude-runs",
        default="",
        help="Optional comma-separated ENA/SRA run accessions to drop before layout/source validation.",
    )
    parser.add_argument("--host", default="", help="Host label for master metadata; defaults to ENA/BioSample host.")
    parser.add_argument("--source", default="stool", help="Sample source label for master metadata.")
    parser.add_argument("--input-type", default="shotgun", help="Input type recorded in master metadata.")
    parser.add_argument("--pipeline-version", default="2.0.0", help="nf-core/taxprofiler release for run command.")
    parser.add_argument(
        "--samplesheet-platform",
        default="",
        help="Override instrument_platform in the taxprofiler samplesheet while preserving true instrument metadata.",
    )
    parser.add_argument("--database-sheet", type=Path, default=default_database_sheet(), help="Taxprofiler database sheet.")
    parser.add_argument("--download", action="store_true", help="Download FASTQ files into the reproduction input directory.")
    parser.add_argument(
        "--use-submitted-fastq-fallback",
        action="store_true",
        help="Use ENA submitted_ftp/submitted_bytes when fastq_ftp is empty for a selected paired run.",
    )
    parser.add_argument(
        "--skip-missing-fastq",
        action="store_true",
        help="Skip runs without direct ENA FASTQ URLs and record them in excluded_runs.tsv.",
    )
    parser.add_argument("--redownload", action="store_true", help="Redownload existing FASTQ files.")
    parser.add_argument("--download-workers", type=int, default=4, help="Concurrent FASTQ downloads, default: 4.")
    parser.add_argument("--force", action="store_true", help="Overwrite generated metadata/provenance files.")
    parser.add_argument("--max-download-gb", type=float, default=10.0, help="Refuse downloads above this estimate.")
    parser.add_argument("--allow-unknown-download-size", action="store_true", help="Allow download when some remote sizes cannot be estimated.")
    parser.add_argument("--max-workspace-gb", type=int, default=MAX_WORKSPACE_GB, help="Workspace soft cap in GB.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="Publication registry TSV.")
    return parser.parse_args()


def workspace_usage_gb(path: Path) -> int:
    total = 0
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [name for name in dirnames if name not in {".git", ".nextflow"}]
        for filename in filenames:
            file_path = Path(dirpath) / filename
            try:
                total += file_path.lstat().st_size
            except OSError:
                continue
    return int(total / (1024**3))


def parse_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def parse_group_map(value: str) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for item in parse_list(value):
        if ":" not in item:
            raise SystemExit(f"Invalid group-map item, expected pattern:group: {item}")
        pattern, group = item.split(":", 1)
        pattern = pattern.strip().lower()
        group = group.strip()
        if not pattern or not group:
            raise SystemExit(f"Invalid group-map item, expected non-empty pattern and group: {item}")
        pairs.append((pattern, group))
    if not pairs:
        raise SystemExit("--group-map must define at least one pattern:group pair")
    return sorted(pairs, key=lambda pair: len(pair[0]), reverse=True)


def group_for_value(value: str, group_map: list[tuple[str, str]]) -> str:
    lowered = value.lower()
    for pattern, group in group_map:
        if pattern in lowered:
            return group
    return "unmapped"


def grouping_value(attrs: dict[str, str], row: dict[str, str], group_attribute: str) -> tuple[str, str]:
    normalized_name = normalize_attr_name(group_attribute)
    if attrs.get(normalized_name, ""):
        return attrs[normalized_name], "biosample"
    for key, value in row.items():
        if normalize_attr_name(key) == normalized_name and value:
            return value, "ena_run"
    return "", "missing"


def ena_filereport(accession: str) -> list[dict[str, str]]:
    url = "https://www.ebi.ac.uk/ena/portal/api/filereport?" + urllib.parse.urlencode(
        {
            "accession": accession,
            "result": "read_run",
            "fields": ",".join(ENA_FIELDS),
            "format": "tsv",
            "download": "false",
        }
    )
    with urllib.request.urlopen(url, timeout=90) as response:
        text = response.read().decode()
    rows = list(csv.DictReader(text.splitlines(), delimiter="\t"))
    if not rows:
        raise SystemExit(f"ENA returned no read_run rows for {accession}")
    return rows


def normalize_attr_name(value: str) -> str:
    return value.strip().lower().replace(" ", "_").replace("-", "_")


def fetch_biosamples(accessions: list[str]) -> dict[str, dict[str, str]]:
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + urllib.parse.urlencode(
        {"db": "biosample", "id": ",".join(accessions), "retmode": "xml"}
    )
    with urllib.request.urlopen(url, timeout=120) as response:
        root = ET.fromstring(response.read())

    records: dict[str, dict[str, str]] = {}
    for biosample in root.iter("BioSample"):
        accession = biosample.attrib.get("accession", "")
        if not accession:
            continue
        attrs: dict[str, str] = {}
        title = biosample.find(".//Description/Title")
        if title is not None:
            attrs["biosample_title"] = " ".join("".join(title.itertext()).split())
        for attr in biosample.iter("Attribute"):
            raw_name = attr.attrib.get("attribute_name") or attr.attrib.get("harmonized_name") or ""
            name = normalize_attr_name(raw_name)
            value = " ".join("".join(attr.itertext()).split())
            if name and value:
                attrs[name] = value
        records[accession] = attrs
    return records


def fastq_source(row: dict[str, str], use_submitted_fallback: bool) -> tuple[str, str, str]:
    if row.get("fastq_ftp", "").strip():
        return "fastq_ftp", row.get("fastq_ftp", ""), row.get("fastq_bytes", "")
    if use_submitted_fallback and row.get("submitted_ftp", "").strip():
        return "submitted_ftp", row.get("submitted_ftp", ""), row.get("submitted_bytes", "")
    return "missing", "", ""


def fastq_urls(raw_urls: str) -> list[str]:
    urls: list[str] = []
    for item in raw_urls.split(";"):
        item = item.strip()
        if not item:
            continue
        if item.startswith(("http://", "https://", "ftp://")):
            urls.append(item)
        else:
            urls.append("https://" + item)
    return urls


def fastq_sizes(raw_sizes: str) -> list[int]:
    sizes: list[int] = []
    for item in raw_sizes.split(";"):
        try:
            sizes.append(int(item))
        except ValueError:
            pass
    return sizes


def estimate_url_size(url: str) -> int:
    try:
        request = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.headers.get("Content-Length", "")
        return int(raw) if raw else 0
    except Exception:
        return 0


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_file(record: dict[str, str], redownload: bool) -> dict[str, str]:
    dest = Path(record["path"])
    if dest.exists() and not redownload:
        record.update(sha256=sha256(dest), bytes=str(dest.stat().st_size), downloaded="true")
        return record
    tmp = dest.with_suffix(dest.suffix + ".part")
    if tmp.exists():
        tmp.unlink()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(record["url"], timeout=240) as response, tmp.open("wb") as handle:
        shutil.copyfileobj(response, handle)
    tmp.replace(dest)
    record.update(sha256=sha256(dest), bytes=str(dest.stat().st_size), downloaded="true")
    return record


def write_rows(path: Path, rows: list[dict[str, str]], fields: list[str], delimiter: str, force: bool) -> None:
    if path.exists() and not force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, delimiter=delimiter, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def safe_rel(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT))


def registry_has_id(path: Path, publication_id: str) -> bool:
    if not path.exists():
        return False
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        return any(row.get("publication_id") == publication_id for row in reader)


def main() -> int:
    args = parse_args()
    usage_gb = workspace_usage_gb(ROOT)
    if usage_gb >= args.max_workspace_gb:
        raise SystemExit(f"Workspace usage {usage_gb} GB is at or above cap {args.max_workspace_gb} GB")
    if args.download_workers < 1:
        raise SystemExit("--download-workers must be at least 1")
    if not args.database_sheet.exists():
        raise SystemExit(f"Database sheet does not exist: {args.database_sheet}")

    group_map = parse_group_map(args.group_map)
    include_groups = set(parse_list(args.include_groups))
    include_runs = set(parse_list(args.include_runs))
    exclude_runs = set(parse_list(args.exclude_runs))
    rows = ena_filereport(args.bioproject)
    if include_runs:
        rows = [row for row in rows if row.get("run_accession", "") in include_runs]
    if exclude_runs:
        rows = [row for row in rows if row.get("run_accession", "") not in exclude_runs]
    if not rows:
        raise SystemExit("No ENA runs remain after --include-runs/--exclude-runs filters")
    sample_accessions = sorted({row.get("sample_accession", "") for row in rows if row.get("sample_accession", "")})
    biosamples = fetch_biosamples(sample_accessions)

    enriched_rows: list[dict[str, str]] = []
    for row in rows:
        attrs = biosamples.get(row.get("sample_accession", ""), {})
        enriched = dict(row)
        for key, value in attrs.items():
            enriched[f"biosample_{key}"] = value
            enriched.setdefault(key, value)
        group_value, group_source = grouping_value(attrs, row, args.group_attribute)
        group = group_for_value(group_value, group_map)
        enriched["grouping_attribute"] = args.group_attribute
        enriched["grouping_source"] = group_source
        enriched["grouping_value"] = group_value
        enriched["group"] = group
        if not include_groups or group in include_groups:
            enriched_rows.append(enriched)

    if not enriched_rows:
        raise SystemExit("No runs remain after BioSample grouping and filters")
    unmapped = sorted({row.get("sample_accession", "") for row in enriched_rows if row.get("group") == "unmapped"})
    if unmapped:
        raise SystemExit("Unmapped BioSample accessions: " + ", ".join(unmapped))

    for row in enriched_rows:
        if row.get("library_strategy") != "WGS":
            raise SystemExit(f"Non-WGS run found: {row.get('run_accession')} strategy={row.get('library_strategy')}")
        if row.get("library_source") != "METAGENOMIC":
            raise SystemExit(f"Non-metagenomic run found: {row.get('run_accession')} source={row.get('library_source')}")
        if row.get("library_layout") != "PAIRED":
            raise SystemExit(f"Non-paired run found: {row.get('run_accession')} layout={row.get('library_layout')}")

    project = args.project_id
    meta_dir = ROOT / "01_metadata" / "_publication_reproduction" / project
    sheet_dir = ROOT / "02_samplesheets" / "_publication_reproduction" / project
    repro_dir = ROOT / "07_results" / "_publication_reproduction" / project
    input_dir = repro_dir / "input"
    run_dir = repro_dir / "taxprofiler" / "run_001"
    report_dir = ROOT / "08_reports" / "publication_reproduction" / project
    run_record_dir = ROOT / "06_runs" / "_publication_reproduction" / project / "taxprofiler"
    for directory in [meta_dir, sheet_dir, input_dir, report_dir, run_record_dir]:
        directory.mkdir(parents=True, exist_ok=True)

    download_records: list[dict[str, str]] = []
    excluded_rows: list[dict[str, str]] = []
    master_rows: list[dict[str, str]] = []
    metadata_rows: list[dict[str, str]] = []
    samplesheet_rows: list[dict[str, str]] = []
    known_total_bytes = 0
    unknown_size_count = 0

    for row in sorted(enriched_rows, key=lambda item: item.get("run_accession", "")):
        run = row["run_accession"]
        source_field, raw_urls, raw_sizes = fastq_source(row, args.use_submitted_fastq_fallback)
        urls = fastq_urls(raw_urls)
        if not urls and args.skip_missing_fastq:
            excluded_rows.append(
                {
                    "run_accession": run,
                    "sample_accession": row.get("sample_accession", ""),
                    "sample_alias": row.get("sample_alias", ""),
                    "host_subject_id": row.get("host_subject_id", ""),
                    "group": row.get("group", ""),
                    "reason": "no_usable_ena_fastq_url",
                    "alternate_source": "NCBI SRA may expose SRA Lite objects, or ENA submitted_ftp may be available with --use-submitted-fastq-fallback.",
                }
            )
            continue
        if len(urls) != 2:
            raise SystemExit(f"Expected exactly two FASTQ URLs for paired run {run}, found {len(urls)}")
        sizes = fastq_sizes(raw_sizes)
        local_paths = []
        for index, url in enumerate(urls, start=1):
            dest = input_dir / f"{run}_{index}.fastq.gz"
            size = sizes[index - 1] if index - 1 < len(sizes) else estimate_url_size(url)
            if size > 0:
                known_total_bytes += size
            else:
                unknown_size_count += 1
            record = {
                "run_accession": run,
                "sample_accession": row.get("sample_accession", ""),
                "sample_alias": row.get("sample_alias", ""),
                "host_subject_id": row.get("host_subject_id", ""),
                "group": row.get("group", ""),
                "url": url,
                "source_field": source_field,
                "path": str(dest),
                "estimated_bytes": str(size),
                "sha256": "",
                "bytes": "0",
                "downloaded": "false",
            }
            download_records.append(record)
            local_paths.append(dest)

        read1 = local_paths[0].resolve()
        read2 = local_paths[1].resolve()
        true_platform = row.get("instrument_platform") or ""
        platform = args.samplesheet_platform or true_platform or "ILLUMINA"
        samplesheet_rows.append(
            {
                "sample": run,
                "run_accession": run,
                "instrument_platform": platform,
                "fastq_1": str(read1),
                "fastq_2": str(read2),
                "fasta": "",
            }
        )
        master_rows.append(
            {
                "sample": run,
                "project": project,
                "input_type": args.input_type,
                "platform": f"true_platform={true_platform}; samplesheet_platform={platform}; model={row.get('instrument_model','')}",
                "read1": str(read1),
                "read2": str(read2),
                "long_reads": "",
                "assembly": "",
                "bins": "",
                "host": args.host or row.get("host") or row.get("biosample_host", ""),
                "group": row.get("group", ""),
                "source": args.source,
                "collection_date": row.get("collection_date", "") or row.get("biosample_collection_date", ""),
                "notes": (
                    f"{args.paper_title}; DOI {args.doi}; BioProject {args.bioproject}; "
                    f"sample_accession={row.get('sample_accession','')}; alias={row.get('sample_alias','')}; "
                    f"host_subject_id={row.get('host_subject_id','')}; {args.group_attribute}={row.get('grouping_value','')}"
                ),
            }
        )
        metadata_rows.append(
            {
                "sampleID": run,
                "group": row.get("group", ""),
                "sample_alias": row.get("sample_alias", ""),
                "sample_accession": row.get("sample_accession", ""),
                "secondary_sample_accession": row.get("secondary_sample_accession", ""),
                "host_subject_id": row.get("host_subject_id", ""),
                "grouping_attribute": args.group_attribute,
                "grouping_value": row.get("grouping_value", ""),
                "host_disease": row.get("host_disease", ""),
                "host_diet": row.get("host_diet", ""),
                "host_age": row.get("host_age", ""),
                "host_sex": row.get("host_sex", ""),
                "collection_date": row.get("collection_date", "") or row.get("biosample_collection_date", ""),
                "publication_id": args.publication_id,
                "doi": args.doi,
                "bioproject": args.bioproject,
            }
        )

    estimated_gb = known_total_bytes / (1024**3)
    if not samplesheet_rows:
        raise SystemExit("No runs with usable FASTQ URLs remain")
    if args.download and estimated_gb > args.max_download_gb:
        raise SystemExit(f"Download estimate {estimated_gb:.3f} GB exceeds --max-download-gb {args.max_download_gb:.3f}")
    if args.download and unknown_size_count and not args.allow_unknown_download_size:
        raise SystemExit(f"{unknown_size_count} FASTQ files had unknown remote sizes; rerun with --allow-unknown-download-size if acceptable")

    if args.download:
        completed: list[dict[str, str]] = []
        with ThreadPoolExecutor(max_workers=args.download_workers) as executor:
            future_to_record = {executor.submit(download_file, dict(record), args.redownload): record for record in download_records}
            for future in as_completed(future_to_record):
                completed.append(future.result())
        download_records = sorted(completed, key=lambda item: (item["run_accession"], item["path"]))

    biosample_fields = sorted({key for attrs in biosamples.values() for key in attrs})
    enriched_fields = ENA_FIELDS + ["grouping_attribute", "grouping_source", "grouping_value", "group"] + biosample_fields
    biosample_rows = []
    for accession, attrs in sorted(biosamples.items()):
        row = {"sample_accession": accession}
        row.update(attrs)
        biosample_rows.append(row)
    write_rows(meta_dir / "ena_run_table.tsv", enriched_rows, enriched_fields, "\t", args.force)
    write_rows(meta_dir / "biosample_attributes.tsv", biosample_rows, ["sample_accession", *biosample_fields], "\t", args.force)
    write_rows(
        meta_dir / "master_metadata.csv",
        master_rows,
        ["sample", "project", "input_type", "platform", "read1", "read2", "long_reads", "assembly", "bins", "host", "group", "source", "collection_date", "notes"],
        ",",
        args.force,
    )
    write_rows(
        meta_dir / "taxprofiler_metadata.tsv",
        metadata_rows,
        [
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
        ],
        "\t",
        args.force,
    )
    write_rows(
        sheet_dir / "taxprofiler_samplesheet.csv",
        samplesheet_rows,
        ["sample", "run_accession", "instrument_platform", "fastq_1", "fastq_2", "fasta"],
        ",",
        args.force,
    )
    write_rows(
        repro_dir / "input_sha256.tsv",
        download_records,
        ["run_accession", "sample_accession", "sample_alias", "host_subject_id", "group", "url", "source_field", "path", "estimated_bytes", "sha256", "bytes", "downloaded"],
        "\t",
        args.force,
    )
    write_rows(
        meta_dir / "excluded_runs.tsv",
        excluded_rows,
        ["run_accession", "sample_accession", "sample_alias", "host_subject_id", "group", "reason", "alternate_source"],
        "\t",
        args.force,
    )

    command = (
        "env NXF_VER=25.04.8 bash 09_scripts/run_taxprofiler.sh "
        f"--samplesheet {safe_rel(sheet_dir / 'taxprofiler_samplesheet.csv')} "
        f"--databases {safe_rel(args.database_sheet)} "
        f"--outdir {safe_rel(run_dir)} "
        f"--pipeline-version {args.pipeline_version} "
        "-- --run_kraken2 --run_bracken --perform_shortread_qc"
    )
    command_path = run_record_dir / "run_001_command.sh"
    if command_path.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {command_path}")
    command_path.write_text("#!/usr/bin/env bash\nset -euo pipefail\n" + command + "\n")
    command_path.chmod(0o755)

    group_counts = {group: sum(1 for row in metadata_rows if row["group"] == group) for group in sorted({row["group"] for row in metadata_rows})}
    provenance = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "publication_id": args.publication_id,
        "registry_record_exists": registry_has_id(args.registry, args.publication_id),
        "project_id": project,
        "paper_title": args.paper_title,
        "doi": args.doi,
        "bioproject": args.bioproject,
        "ena_source": "https://www.ebi.ac.uk/ena/portal/api/filereport",
        "biosample_source": "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=biosample",
        "run_count": len(enriched_rows),
        "usable_fastq_run_count": len(samplesheet_rows),
        "excluded_run_count": len(excluded_rows),
        "excluded_run_reasons": sorted({row["reason"] for row in excluded_rows}),
        "estimated_fastq_bytes": known_total_bytes,
        "estimated_fastq_gb": round(estimated_gb, 6),
        "unknown_size_count": unknown_size_count,
        "downloaded": args.download,
        "download_workers": args.download_workers if args.download else 0,
        "use_submitted_fastq_fallback": args.use_submitted_fastq_fallback,
        "fastq_source_fields": sorted({record.get("source_field", "") for record in download_records}),
        "group_attribute": args.group_attribute,
        "group_map": [{"pattern": pattern, "group": group} for pattern, group in group_map],
        "include_runs": sorted(include_runs),
        "exclude_runs": sorted(exclude_runs),
        "group_counts": group_counts,
        "pipeline": "nf-core/taxprofiler",
        "pipeline_version": args.pipeline_version,
        "samplesheet_platform_override": args.samplesheet_platform,
        "true_instrument_platforms": sorted({row.get("instrument_platform", "") for row in enriched_rows}),
        "database_sheet": str(args.database_sheet),
        "workspace_usage_gb_before": usage_gb,
        "paths": {
            "metadata_dir": str(meta_dir),
            "samplesheet": str(sheet_dir / "taxprofiler_samplesheet.csv"),
            "input_dir": str(input_dir),
            "run_dir": str(run_dir),
            "report_dir": str(report_dir),
            "command": str(command_path),
        },
    }
    provenance_path = meta_dir / "preparation_provenance.json"
    if provenance_path.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite existing file without --force: {provenance_path}")
    provenance_path.write_text(json.dumps(provenance, indent=2) + "\n")

    print(
        json.dumps(
            {
                "status": "PASS",
                "project_id": project,
                "run_count": len(enriched_rows),
                "usable_fastq_run_count": len(samplesheet_rows),
                "excluded_run_count": len(excluded_rows),
                "group_counts": group_counts,
                "estimated_fastq_gb": round(estimated_gb, 6),
                "downloaded": args.download,
                "command": str(command_path),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

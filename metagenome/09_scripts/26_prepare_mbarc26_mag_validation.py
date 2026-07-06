#!/usr/bin/env python3
"""Prepare MBARC26 defined-community data for MAG validation.

This helper records source provenance for the Singer et al. MBARC-26 mock
community, optionally downloads the primary Illumina reads and reference FASTA
files, and prepares a bounded nf-core/mag command. It does not report a
biological PASS; scoring must be done after a pipeline run against the recorded
reference genomes.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ID = "mbarc26_mock_community"
REGISTRY = ROOT / "01_metadata" / "_mag_biological_validation" / "mag_candidate_registry.tsv"
REPORT_DIR = ROOT / "08_reports" / "mag_biological_validation"
INPUT_DIR = ROOT / "07_results" / "_mag_biological_validation" / PROJECT_ID / "input"
READ_DIR = INPUT_DIR / "reads"
REFERENCE_DIR = INPUT_DIR / "references"
SHEET_DIR = ROOT / "02_samplesheets" / "_mag_biological_validation" / PROJECT_ID
RUN_DIR = ROOT / "06_runs" / "_mag_biological_validation" / PROJECT_ID / "mag"
SAMPLESHEET = SHEET_DIR / "mag_samplesheet.csv"
RUN_COMMAND = RUN_DIR / "run_001_command.sh"
DOWNLOAD_COMMAND = RUN_DIR / "download_artifacts_command.sh"
SCORE_COMMAND = RUN_DIR / "score_alignment_truth_command.sh"
REFERENCE_MANIFEST = ROOT / "01_metadata" / "_mag_biological_validation" / "mbarc26_reference_manifest.tsv"
READ_MANIFEST = INPUT_DIR / "mbarc26_read_manifest.tsv"
SUMMARY_JSON = REPORT_DIR / "mbarc26_source_size_audit.json"
SUMMARY_MD = REPORT_DIR / "mbarc26_source_size_audit.md"
CONFIG_PATH = ROOT / "05_configs" / "mbarc26_high_parallel.config"
USER_AGENT = "metagenome-workspace-mbarc26-prep/1.0"
MAG_VERSION_FALLBACK = "5.4.2"
EXPECTED_FIRST_RUN_DISK_GB = 150.0
RUN_BUFFER_GB = 110.0

ARTICLE_URL = "https://pmc.ncbi.nlm.nih.gov/articles/PMC5037974/"
ARTICLE_XML_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=5037974&rettype=xml"
ARTICLE_DOI = "10.1038/sdata.2016.81"
ENA_PROJECT_URL = "https://www.ebi.ac.uk/ena/browser/view/PRJNA324704"
ENA_ILLUMINA_URL = "https://www.ebi.ac.uk/ena/browser/view/SRR3656745"
ENA_PACBIO_URL = "https://www.ebi.ac.uk/ena/browser/view/SRR3656744"

READS = [
    {
        "run_accession": "SRR3656745",
        "read_label": "short_reads_1",
        "selected_for_run": True,
        "library_layout": "PAIRED",
        "instrument_platform": "ILLUMINA",
        "instrument_model": "Illumina HiSeq 2000",
        "ena_fastq_ftp": "ftp.sra.ebi.ac.uk/vol1/fastq/SRR365/005/SRR3656745/SRR3656745_1.fastq.gz",
        "download_url": "https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR365/005/SRR3656745/SRR3656745_1.fastq.gz",
        "filename": "SRR3656745_1.fastq.gz",
        "bytes": 20622270265,
        "md5": "59dc65f3a160acaac5e6386c2d0704fb",
        "role": "primary_illumina_r1",
    },
    {
        "run_accession": "SRR3656745",
        "read_label": "short_reads_2",
        "selected_for_run": True,
        "library_layout": "PAIRED",
        "instrument_platform": "ILLUMINA",
        "instrument_model": "Illumina HiSeq 2000",
        "ena_fastq_ftp": "ftp.sra.ebi.ac.uk/vol1/fastq/SRR365/005/SRR3656745/SRR3656745_2.fastq.gz",
        "download_url": "https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR365/005/SRR3656745/SRR3656745_2.fastq.gz",
        "filename": "SRR3656745_2.fastq.gz",
        "bytes": 20918892488,
        "md5": "9a2763db68a26b31ad98bc0846a5b64a",
        "role": "primary_illumina_r2",
    },
    {
        "run_accession": "SRR3656744",
        "read_label": "long_reads_optional",
        "selected_for_run": False,
        "library_layout": "SINGLE",
        "instrument_platform": "PACBIO_SMRT",
        "instrument_model": "PacBio RS II",
        "ena_fastq_ftp": "ftp.sra.ebi.ac.uk/vol1/fastq/SRR365/004/SRR3656744/SRR3656744_subreads.fastq.gz",
        "download_url": "https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR365/004/SRR3656744/SRR3656744_subreads.fastq.gz",
        "filename": "SRR3656744_subreads.fastq.gz",
        "bytes": 45130344,
        "md5": "d9318beb622c847f9065751ccbdf5cea",
        "role": "optional_pacbio_deferred",
    },
]

PHYLUM_NAMES = {
    "AD": "Acidobacteria",
    "AT": "Actinobacteria",
    "B": "Bacteroidetes",
    "D": "Deinococcus-Thermus",
    "E": "Euryarchaeota",
    "F": "Firmicutes",
    "P": "Proteobacteria",
    "S": "Spirochaetes",
    "T": "Thermotogae",
    "V": "Verrucomicrobia",
}

REFERENCE_ROWS = [
    ("Terriglobus roseus DSM 18391", "AD", "Soil", "NC_018014", 5227858, "60.3", "18.3", 1, 2),
    ("Corynebacterium glutamicum ATCC 13032", "AT", "Sewage", "NC_003450", 3309401, "53.8", "NA*", 1, 6),
    ("Nocardiopsis dassonvillei DSM 43111", "AT", "Soil", "NC_014211", 6543312, "72.7", "0.2", 2, 5),
    ("Olsenella uli DSM 7084", "AT", "Human gingival crevice", "NC_014363", 2051896, "64.7", "0.46", 1, 1),
    ("Segniliparus rotundus DSM 44985", "AT", "Human sputum", "NC_014168", 3157527, "66.8", "0.92", 1, 1),
    ("Echinicola vietnamensis DSM 17526", "B", "Seawater collected in a mussel farm", "NC_019904", 5608040, "44.8", "4.34", 1, 4),
    ("Meiothermus silvanus DSM 9946", "D", "Hot spring (50 C)", "NC_014212", 3721669, "62.7", "6.54", 3, 2),
    ("Clostridium perfringens ATCC 13124", "F", "Bovine", "NC_008261", 3256683, "28.4", "2.02", 1, 20),
    ("Clostridium thermocellum ATCC 27405", "F", "Various", "NC_009012", 3843301, "39", "7.51", 1, 4),
    ("Desulfosporosinus acidiphilus SJ4 DSM 22704", "F", "Pond sediment", "NC_018068", 4991181, "42.1", "4.08", 3, 9),
    ("Desulfosporosinus meridiei DSM 13257", "F", "Aquifer groundwater", "NC_018515", 4873567, "41.8", "2.89", 1, 11),
    ("Desulfotomaculum gibsoniae DSM 7213", "F", "Freshwater mud", "NC_021184", 4855529, "45.5", "5.99", 1, 8),
    ("Streptococcus pyogenes M1 GAS SF370", "F", "Infected wound", "NC_002737", 1852441, "38.5", "NA*", 1, 6),
    ("Thermobacillus composti KWC4, DSM 18247", "F", "Composting reactor", "NC_019897", 4355525, "60.1", "7.14", 2, 5),
    ("Escherichia coli K-12, MG1655", "P", "Human stool", "NC_000913", 4639675, "50.8", "6.7", 1, 7),
    ("Frateuria aurantia DSM 6220", "P", "Lilium auratium", "NC_017033", 3603458, "63.4", "1.32", 1, 4),
    ("Hirschia baltica ATCC 49814", "P", "Brackish water", "NC_012982", 3540114, "45.2", "0.45", 2, 2),
    ("Pseudomonas stutzeri RCH2", "P", "Cr-contaminated aquifer", "NC_019936", 4600489, "62.5", "1.83", 4, 4),
    ("Salmonella bongori NCTC 12419", "P", "African frog", "NC_015761", 4460105, "51.3", "2.36", 1, 7),
    ("Salmonella enterica subsp. arizonae serovar RSK2980", "P", "Animal tissue", "NC_010067", 4600800, "51.4", "2.42", 1, 7),
    ("Spirochaeta smaragdinae DSM 11293", "S", "Oil field", "NC_014364", 4653970, "49", "2.01", 1, 2),
    ("Fervidobacterium pennivorans DSM 9078", "T", "Hot mud of spa", "NC_017095", 2166381, "39", "4.04", 1, 2),
    ("Coraliomargarita akajimensis DSM 45221", "V", "Seawater", "NC_014008", 3750771, "53.6", "1.07", 1, 2),
    ("Halovivax ruber XH-70", "E", "Saline lake", "CP003050.1", 3223876, "64.3", "NA*", 1, 2),
    ("Natronobacterium gregoryi SP2", "E", "Solar saltworks", "NC_019792.1", 3788356, "62.2", "4.22", 1, 3),
    ("Natronococcus occultus DSM 3396", "E", "Lake", "NC_019974.1", 4314118, "64.7", "0.91", 3, 4),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Record MBARC26 source provenance, optionally download primary Illumina "
            "reads/reference FASTAs, and prepare a bounded nf-core/mag run."
        )
    )
    parser.add_argument("--plan", action="store_true", help="Plan/audit only. This is the default if no action flag is used.")
    parser.add_argument("--download-reads", action="store_true", help="Download the selected primary Illumina FASTQs.")
    parser.add_argument("--download-references", action="store_true", help="Download the 26 NCBI nucleotide reference FASTAs.")
    parser.add_argument("--write-samplesheet", action="store_true", help="Write nf-core/mag samplesheet after primary FASTQs exist.")
    parser.add_argument("--write-run-command", action="store_true", help="Write or refresh the run command script.")
    parser.add_argument("--write-score-command", action="store_true", help="Write or refresh the post-run alignment-scoring command.")
    parser.add_argument("--no-write-command-files", action="store_true", help="Do not write download/run command scripts during planning.")
    parser.add_argument("--update-registry", action="store_true", help="Update the MBARC26 row in the MAG candidate registry.")
    parser.add_argument("--force", action="store_true", help="Overwrite generated samplesheets/commands or redownload existing files.")
    parser.add_argument("--download-workers", type=int, default=2, help="Parallel primary-read downloads, default: 2.")
    parser.add_argument("--read-downloader", choices=["auto", "python", "aria2"], default="auto", help="Downloader for primary reads. auto uses aria2c when available.")
    parser.add_argument("--reference-workers", type=int, default=3, help="Parallel reference FASTA downloads, default: 3.")
    parser.add_argument("--timeout", type=int, default=300, help="Network timeout in seconds.")
    parser.add_argument("--retries", type=int, default=3, help="Network retries per request.")
    parser.add_argument("--max-workspace-gb", type=float, default=500.0, help="Hard workspace cap in GB.")
    parser.add_argument(
        "--max-projected-workspace-gb",
        type=float,
        default=450.0,
        help="Refuse downloads if projected workspace use exceeds this GB value.",
    )
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    return parser.parse_args()


def pipeline_version() -> str:
    env_path = ROOT / "05_configs" / "pipeline_versions.env"
    if not env_path.exists():
        return MAG_VERSION_FALLBACK
    for line in env_path.read_text().splitlines():
        if line.startswith("MAG_VERSION="):
            value = line.split("=", 1)[1].strip()
            return value or MAG_VERSION_FALLBACK
    return MAG_VERSION_FALLBACK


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


def file_digest(path: Path, algorithm: str) -> str:
    digest = hashlib.new(algorithm)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_url_with_retries(request: urllib.request.Request, timeout: int, retries: int):
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            return urllib.request.urlopen(request, timeout=timeout)
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            if attempt < retries:
                time.sleep(min(30, attempt * 5))
    raise RuntimeError(f"Request failed after {retries} attempts: {request.full_url}: {last_error}")


def gi_bytes(bytes_value: int) -> float:
    return round(bytes_value / (1024**3), 3)


def read_entries() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for item in READS:
        path = READ_DIR / str(item["filename"])
        row = dict(item)
        row["source"] = "ENA file report for PRJNA324704"
        row["source_url"] = ENA_ILLUMINA_URL if item["run_accession"] == "SRR3656745" else ENA_PACBIO_URL
        row["local_path"] = str(path)
        row["download_gib"] = gi_bytes(int(item["bytes"]))
        row["exists"] = path.exists()
        row["local_bytes"] = path.stat().st_size if path.exists() else 0
        row["local_md5"] = file_digest(path, "md5") if path.exists() else ""
        row["md5_matches"] = row["local_md5"] == item["md5"] if path.exists() else False
        rows.append(row)
    return rows


def reference_entries() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for organism, phylum_code, source, accession, genome_size, gc, repeats, scaffolds, rrna_16s in REFERENCE_ROWS:
        local_path = REFERENCE_DIR / f"{accession}.fna"
        role = "archaea" if phylum_code == "E" else "bacteria"
        download_url = (
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?"
            + urllib.parse.urlencode({"db": "nuccore", "id": accession, "rettype": "fasta", "retmode": "text"})
        )
        row = {
            "organism_label": organism,
            "taxon_id": "",
            "expected_rank_or_taxon": PHYLUM_NAMES[phylum_code],
            "phylum_code": phylum_code,
            "reference_accession": accession,
            "assembly_accession": "",
            "source_url": f"https://www.ncbi.nlm.nih.gov/nuccore/{accession}",
            "download_url": download_url,
            "evidence_source": f"Singer et al. Scientific Data 2016 Table 1; {ARTICLE_URL}",
            "expected_genome_size": genome_size,
            "gc_percent": gc,
            "repeat_percent": repeats,
            "scaffold_count": scaffolds,
            "rrna_16s_copies": rrna_16s,
            "isolation_source": source,
            "role": role,
            "license_or_reuse": "Article CC-BY-4.0; GenBank nucleotide records are public NCBI records",
            "confidence": "HIGH_TABLE_DERIVED",
            "notes": "Assembly accession not required for first reference-alignment scoring; use the table GenBank nucleotide accession for FASTA download.",
            "local_path": str(local_path),
            "exists": local_path.exists(),
            "local_bytes": local_path.stat().st_size if local_path.exists() else 0,
            "sha256": file_digest(local_path, "sha256") if local_path.exists() else "",
        }
        rows.append(row)
    return rows


def refresh_entries(reads: list[dict[str, object]], references: list[dict[str, object]]) -> None:
    fresh_reads = {str(row["filename"]): row for row in read_entries()}
    for row in reads:
        row.update(fresh_reads[str(row["filename"])])
    fresh_refs = {str(row["reference_accession"]): row for row in reference_entries()}
    for row in references:
        row.update(fresh_refs[str(row["reference_accession"])])


def check_disk_gate(summary: dict[str, object], args: argparse.Namespace) -> None:
    workspace_before = float(summary["workspace_gb_before"])
    projected_download = float(summary["projected_workspace_after_requested_downloads_gb"])
    projected_run = float(summary["projected_workspace_after_first_run_gb"])
    if workspace_before >= args.max_workspace_gb:
        raise SystemExit(f"Workspace is already {workspace_before} GB, at or above {args.max_workspace_gb} GB")
    if projected_download > args.max_projected_workspace_gb:
        raise SystemExit(
            f"Projected workspace after requested downloads is {projected_download} GB, above {args.max_projected_workspace_gb} GB"
        )
    if projected_run > args.max_projected_workspace_gb:
        raise SystemExit(
            f"Projected workspace after first run is {projected_run} GB, above {args.max_projected_workspace_gb} GB"
        )


def should_use_aria2(args: argparse.Namespace) -> bool:
    if args.read_downloader == "aria2":
        if not shutil.which("aria2c"):
            raise RuntimeError("--read-downloader aria2 requested, but aria2c was not found")
        return True
    if args.read_downloader == "python":
        return False
    return shutil.which("aria2c") is not None


def verify_existing_read(row: dict[str, object], destination: Path) -> bool:
    expected = int(row["bytes"])
    expected_md5 = str(row["md5"])
    if not destination.exists():
        return False
    actual_size = destination.stat().st_size
    actual_md5 = file_digest(destination, "md5")
    if actual_size != expected:
        raise RuntimeError(f"Existing FASTQ has wrong size: {destination} ({actual_size} != {expected})")
    if actual_md5 != expected_md5:
        raise RuntimeError(f"Existing FASTQ has wrong md5: {destination} ({actual_md5} != {expected_md5})")
    return True


def download_read_aria2(row: dict[str, object], force: bool) -> None:
    destination = Path(str(row["local_path"]))
    part = destination.with_suffix(destination.suffix + ".part")
    if destination.exists() and not force:
        verify_existing_read(row, destination)
        print(f"FASTQ exists, skipping: {destination}", flush=True)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    if force:
        for path in [destination, part, Path(str(part) + ".aria2")]:
            if path.exists():
                path.unlink()
    cmd = [
        "aria2c",
        "-c",
        "-x",
        "8",
        "-s",
        "8",
        "--file-allocation=none",
        "--summary-interval=60",
        "--console-log-level=warn",
        "-d",
        str(destination.parent),
        "-o",
        part.name,
        str(row["download_url"]),
    ]
    print(f"Downloading {row['filename']} with aria2c", flush=True)
    subprocess.run(cmd, check=True)
    if not part.exists():
        raise RuntimeError(f"aria2c did not create expected partial output: {part}")
    expected = int(row["bytes"])
    actual = part.stat().st_size
    if actual != expected:
        raise RuntimeError(f"aria2c output has wrong size: {part} ({actual} != {expected})")
    actual_md5 = file_digest(part, "md5")
    if actual_md5 != str(row["md5"]):
        raise RuntimeError(f"aria2c output has wrong md5: {part} ({actual_md5} != {row['md5']})")
    part.replace(destination)


def download_read(row: dict[str, object], timeout: int, retries: int, force: bool) -> None:
    destination = Path(str(row["local_path"]))
    expected = int(row["bytes"])
    expected_md5 = str(row["md5"])
    if destination.exists() and not force:
        verify_existing_read(row, destination)
        print(f"FASTQ exists, skipping: {destination}", flush=True)
        return

    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    if force and tmp.exists():
        tmp.unlink()
    existing = tmp.stat().st_size if tmp.exists() else 0
    if existing > expected:
        raise RuntimeError(f"Partial FASTQ is larger than expected: {tmp} ({existing} > {expected})")
    if existing == expected:
        tmp.replace(destination)
        existing = 0

    headers = {"User-Agent": USER_AGENT}
    if existing:
        headers["Range"] = f"bytes={existing}-"
    request = urllib.request.Request(str(row["download_url"]), headers=headers)
    print(f"Downloading {row['filename']} from {row['download_url']}", flush=True)
    if existing:
        print(f"  Resuming from {gi_bytes(existing)} GiB", flush=True)
    with read_url_with_retries(request, timeout=timeout, retries=retries) as response:
        status = getattr(response, "status", response.getcode())
        mode = "ab" if existing and status == 206 else "wb"
        copied = existing if mode == "ab" else 0
        if existing and status != 206:
            print("  Server did not honor Range request; restarting this FASTQ", flush=True)
        next_notice = ((copied // (1024**3)) + 1) * (1024**3)
        with tmp.open(mode) as handle:
            while True:
                chunk = response.read(8 * 1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
                copied += len(chunk)
                if copied >= next_notice:
                    print(f"  {row['filename']}: {gi_bytes(copied)} GiB downloaded", flush=True)
                    next_notice += 1024**3
    actual_size = tmp.stat().st_size
    if actual_size != expected:
        raise RuntimeError(f"Downloaded FASTQ has wrong size: {tmp} ({actual_size} != {expected})")
    tmp_md5 = file_digest(tmp, "md5")
    if tmp_md5 != expected_md5:
        raise RuntimeError(f"Downloaded FASTQ has wrong md5: {tmp} ({tmp_md5} != {expected_md5})")
    tmp.replace(destination)


def download_reference(row: dict[str, object], timeout: int, retries: int, force: bool) -> None:
    destination = Path(str(row["local_path"]))
    if destination.exists() and not force:
        if destination.stat().st_size == 0:
            raise RuntimeError(f"Existing reference FASTA is empty: {destination}")
        print(f"Reference exists, skipping: {destination}", flush=True)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    if tmp.exists():
        tmp.unlink()
    request = urllib.request.Request(str(row["download_url"]), headers={"User-Agent": USER_AGENT})
    with read_url_with_retries(request, timeout=timeout, retries=retries) as response:
        with tmp.open("wb") as handle:
            shutil.copyfileobj(response, handle, length=1024 * 1024)
    text_start = tmp.read_text(errors="replace")[:1]
    if text_start != ">":
        raise RuntimeError(f"Reference download did not produce FASTA: {tmp}")
    tmp.replace(destination)


def write_tsv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def write_manifests(reads: list[dict[str, object]], references: list[dict[str, object]]) -> None:
    write_tsv(
        READ_MANIFEST,
        reads,
        [
            "run_accession",
            "read_label",
            "selected_for_run",
            "role",
            "library_layout",
            "instrument_platform",
            "instrument_model",
            "ena_fastq_ftp",
            "download_url",
            "filename",
            "bytes",
            "download_gib",
            "md5",
            "source",
            "source_url",
            "local_path",
            "exists",
            "local_bytes",
            "local_md5",
            "md5_matches",
        ],
    )
    write_tsv(
        REFERENCE_MANIFEST,
        references,
        [
            "organism_label",
            "taxon_id",
            "expected_rank_or_taxon",
            "phylum_code",
            "reference_accession",
            "assembly_accession",
            "source_url",
            "download_url",
            "evidence_source",
            "expected_genome_size",
            "gc_percent",
            "repeat_percent",
            "scaffold_count",
            "rrna_16s_copies",
            "isolation_source",
            "role",
            "license_or_reuse",
            "confidence",
            "notes",
            "local_path",
            "exists",
            "local_bytes",
            "sha256",
        ],
    )


def write_samplesheet(reads: list[dict[str, object]], force: bool) -> bool:
    selected = [row for row in reads if row["selected_for_run"]]
    missing = [str(row["local_path"]) for row in selected if not Path(str(row["local_path"])).exists()]
    bad_md5 = [str(row["local_path"]) for row in selected if Path(str(row["local_path"])).exists() and not row.get("md5_matches")]
    if missing:
        raise RuntimeError("Cannot write samplesheet until primary FASTQs exist:\n" + "\n".join(missing))
    if bad_md5:
        raise RuntimeError("Cannot write samplesheet because primary FASTQ md5 validation failed:\n" + "\n".join(bad_md5))
    if SAMPLESHEET.exists() and not force:
        print(f"Samplesheet exists, leaving unchanged: {SAMPLESHEET}", flush=True)
        return False
    by_label = {str(row["read_label"]): row for row in selected}
    SHEET_DIR.mkdir(parents=True, exist_ok=True)
    with SAMPLESHEET.open("w", newline="") as handle:
        fields = ["sample", "group", "short_reads_1", "short_reads_2", "long_reads", "short_reads_platform", "long_reads_platform"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerow(
            {
                "sample": "MBARC26_ILLUMINA",
                "group": PROJECT_ID,
                "short_reads_1": by_label["short_reads_1"]["local_path"],
                "short_reads_2": by_label["short_reads_2"]["local_path"],
                "long_reads": "",
                "short_reads_platform": "ILLUMINA",
                "long_reads_platform": "",
            }
        )
    return True


def write_download_command(force: bool) -> bool:
    if DOWNLOAD_COMMAND.exists() and not force:
        print(f"Download command exists, leaving unchanged: {DOWNLOAD_COMMAND}", flush=True)
        return False
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    text = f"""#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${{BASH_SOURCE[0]}}")/../../../.." && pwd)"

python3 "$ROOT/09_scripts/26_prepare_mbarc26_mag_validation.py" \\
  --download-reads \\
  --download-references \\
  --download-workers 2 \\
  --read-downloader aria2 \\
  --reference-workers 3 \\
  --write-samplesheet \\
  --write-run-command \\
  --update-registry
"""
    DOWNLOAD_COMMAND.write_text(text)
    DOWNLOAD_COMMAND.chmod(0o755)
    return True


def write_run_command(force: bool) -> bool:
    if RUN_COMMAND.exists() and not force:
        print(f"Run command exists, leaving unchanged: {RUN_COMMAND}", flush=True)
        return False
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    version = pipeline_version()
    outdir = ROOT / "07_results" / "_mag_biological_validation" / PROJECT_ID / "mag" / "run_001"
    text = f"""#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${{BASH_SOURCE[0]}}")/../../../.." && pwd)"
SHEET="$ROOT/{SAMPLESHEET.relative_to(ROOT)}"
OUTDIR="$ROOT/{outdir.relative_to(ROOT)}"

if [[ ! -s "$SHEET" ]]; then
  printf 'ERROR: missing samplesheet: %s\\nRun {DOWNLOAD_COMMAND.relative_to(ROOT)} first.\\n' "$SHEET" >&2
  exit 1
fi

bash "$ROOT/09_scripts/run_mag.sh" \\
  --samplesheet "$SHEET" \\
  --outdir "$OUTDIR" \\
  --pipeline-version {version} \\
  --extra-config "$ROOT/{CONFIG_PATH.relative_to(ROOT)}" \\
  -- \\
  --skip_ale true \\
  --binning_map_mode own \\
  --skip_spades true \\
  --skip_spadeshybrid true \\
  --skip_maxbin2 true \\
  --skip_concoct true \\
  --skip_comebin true \\
  --skip_metabinner true \\
  --skip_semibin true \\
  --skip_prokka true \\
  --skip_gtdbtk true \\
  --run_busco false \\
  --run_checkm false \\
  --run_checkm2 false \\
  --run_virus_identification false
"""
    RUN_COMMAND.write_text(text)
    RUN_COMMAND.chmod(0o755)
    return True


def write_score_command(force: bool) -> bool:
    if SCORE_COMMAND.exists() and not force:
        print(f"Score command exists, leaving unchanged: {SCORE_COMMAND}", flush=True)
        return False
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    outdir = ROOT / "07_results" / "_mag_biological_validation" / PROJECT_ID / "mag" / "run_001"
    text = f"""#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${{BASH_SOURCE[0]}}")/../../../.." && pwd)"
OUTDIR="$ROOT/{outdir.relative_to(ROOT)}"

python3 "$ROOT/09_scripts/17_assert_mag_reproduction.py" \
  --id {PROJECT_ID} \
  --result-dir "$OUTDIR" \
  --claim-mode truth_set \
  --expected-claim "Defined MBARC26 community assembly/binning with reference-alignment proxy scoring" \
  --expected-assembly-min-bp 1000000 \
  --expected-bin-min 1 \
  --json

python3 "$ROOT/09_scripts/27_score_mbarc26_alignment_truth.py" \
  --result-dir "$OUTDIR" \
  --update-registry \
  --json
"""
    SCORE_COMMAND.write_text(text)
    SCORE_COMMAND.chmod(0o755)
    return True


def candidate_status(reads: list[dict[str, object]]) -> str:
    selected = [row for row in reads if row["selected_for_run"]]
    all_reads = all(Path(str(row["local_path"])).exists() and row.get("md5_matches") for row in selected)
    if all_reads and SAMPLESHEET.exists():
        return "RUNNABLE"
    return "READY_TO_STAGE"


def update_registry(reads: list[dict[str, object]], summary: dict[str, object]) -> None:
    if not REGISTRY.exists():
        raise RuntimeError(f"Registry not found: {REGISTRY}")
    with REGISTRY.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        fields = reader.fieldnames or []
        records = [dict(row) for row in reader]
    status = candidate_status(reads)
    for record in records:
        if record.get("candidate_id") != PROJECT_ID:
            continue
        record["status"] = status
        record["source_url"] = ARTICLE_URL
        record["doi"] = ARTICLE_DOI
        record["dataset_repository"] = "NCBI/ENA; NCBI GenBank nucleotide references"
        record["dataset_id"] = "PRJNA324704; SRR3656745 Illumina; SRR3656744 PacBio optional; 26 Table-1 GenBank nucleotide accessions"
        record["estimated_download_gb"] = f"{float(summary['selected_illumina_download_gib']):.3f}"
        record["expected_disk_gb"] = f"{EXPECTED_FIRST_RUN_DISK_GB:.3f}"
        record["run_count"] = "1 planned primary Illumina paired-end run; optional PacBio hybrid run deferred"
        record["truth_set_or_claim"] = (
            "Defined MBARC-26 community with 23 bacterial and 3 archaeal finished genomes from article Table 1; "
            "reference-alignment scoring planned, no CAMI-format truth file"
        )
        record["biological_question"] = (
            "Can nf-core/mag recover assemblies and MetaBAT2 bins consistent with a defined isolate mock community "
            "whose complete reference genomes are public?"
        )
        record["expected_outputs"] = (
            "MEGAHIT assembly, MetaBAT2 bins, MultiQC/provenance, and post-run reference-alignment recovery/purity proxy table"
        )
        record["selection_decision"] = (
            "Ready to stage as the next defined-community MAG benchmark after CAMI2 and CAMI1; weaker than CAMI truth, "
            "but biologically meaningful because reference genomes are explicitly defined."
        )
        if status == "RUNNABLE":
            record["next_action"] = (
                f"Run {RUN_COMMAND.relative_to(ROOT)}; after completion run {SCORE_COMMAND.relative_to(ROOT)} "
                f"to score bins against {REFERENCE_MANIFEST.relative_to(ROOT)}."
            )
        else:
            record["next_action"] = f"Run {DOWNLOAD_COMMAND.relative_to(ROOT)} to stage reads/references and write the samplesheet."
        record["author_code_status"] = "DOC_ONLY"
        record["author_code_url"] = ARTICLE_URL
        record["license_or_reuse"] = (
            "Singer et al. article is CC-BY-4.0 and metadata CC0; ENA/SRA reads and NCBI GenBank references are public archive records."
        )
        record["notes"] = (
            f"MBARC26 audit recorded {len(REFERENCE_ROWS)} table-derived reference accessions and exact ENA FASTQ URLs/md5s. "
            "Primary run uses SRR3656745 paired Illumina only; SRR3656744 PacBio is optional and SRR6392275 sequin-spike data is excluded. "
            "First run uses --keep_phix true and defers GTDB-Tk, BUSCO, CheckM, CheckM2, CAT, MaxBin2, extra binners, and official AMBER. "
            f"Audit report: {SUMMARY_MD.relative_to(ROOT)}."
        )
    tmp = REGISTRY.with_suffix(REGISTRY.suffix + ".tmp")
    with tmp.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fields)
        writer.writeheader()
        for record in records:
            writer.writerow({field: record.get(field, "") for field in fields})
    tmp.replace(REGISTRY)


def write_reports(reads: list[dict[str, object]], references: list[dict[str, object]], summary: dict[str, object]) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARY_JSON.write_text(json.dumps({"summary": summary, "reads": reads, "references": references}, indent=2) + "\n")
    with SUMMARY_MD.open("w") as handle:
        handle.write("# MBARC26 Source and Size Audit\n\n")
        handle.write(f"Status: `{summary['status']}`\n\n")
        handle.write(f"Generated: `{summary['finished_utc']}`\n\n")
        handle.write(f"Workspace before: `{summary['workspace_gb_before']} GB`\n\n")
        handle.write(f"Primary Illumina download: `{summary['selected_illumina_download_gib']} GiB`\n\n")
        handle.write(f"Optional PacBio download: `{summary['optional_pacbio_download_gib']} GiB`\n\n")
        handle.write(f"Expected first-run added disk: `{summary['expected_first_run_disk_gb']} GB`\n\n")
        handle.write(f"Projected workspace after first run: `{summary['projected_workspace_after_first_run_gb']} GB`\n\n")
        handle.write(f"Workspace stop gate: `{summary['projected_workspace_stop_gate_gb']} GB`\n\n")
        handle.write("## Decision\n\n")
        handle.write(
            "MBARC26 is ready to stage as a bounded defined-community MAG benchmark. "
            "It is not a CAMI/AMBER truth set, so results must be reported as reference-alignment proxy metrics.\n\n"
        )
        handle.write("## Primary Sources\n\n")
        handle.write(f"- Article: {ARTICLE_URL}\n")
        handle.write(f"- DOI: {ARTICLE_DOI}\n")
        handle.write(f"- ENA project: {ENA_PROJECT_URL}\n")
        handle.write(f"- Primary Illumina run: {ENA_ILLUMINA_URL}\n")
        handle.write(f"- Optional PacBio run: {ENA_PACBIO_URL}\n\n")
        handle.write("The article license is CC-BY-4.0 and the associated metadata are released under CC0. ")
        handle.write("The audit uses Table 1 GenBank nucleotide accessions as the reference source.\n\n")
        handle.write("Author/benchmark code status: `DOC_ONLY`; no runnable author workflow URL is recorded for this benchmark.\n\n")
        handle.write("## Read Files\n\n")
        handle.write("| Run | Role | Selected | Size GiB | MD5 | Local exists |\n")
        handle.write("| --- | --- | --- | ---: | --- | --- |\n")
        for row in reads:
            handle.write(
                f"| `{row['run_accession']}` | {row['role']} | {row['selected_for_run']} | "
                f"{row['download_gib']} | `{row['md5']}` | {row['exists']} |\n"
            )
        handle.write("\n## Reference Manifest\n\n")
        handle.write(f"Reference rows: `{len(references)}`\n\n")
        handle.write(f"Manifest: `{REFERENCE_MANIFEST.relative_to(ROOT)}`\n\n")
        bacteria = sum(1 for row in references if row["role"] == "bacteria")
        archaea = sum(1 for row in references if row["role"] == "archaea")
        handle.write(f"Composition from Table 1: `{bacteria}` bacteria and `{archaea}` archaea.\n\n")
        handle.write("## Run Preparation\n\n")
        handle.write(f"Download/stage command: `{DOWNLOAD_COMMAND.relative_to(ROOT)}`\n\n")
        handle.write(f"Run command: `{RUN_COMMAND.relative_to(ROOT)}`\n\n")
        handle.write(f"Post-run scoring command: `{SCORE_COMMAND.relative_to(ROOT)}`\n\n")
        handle.write(f"Samplesheet after staging: `{SAMPLESHEET.relative_to(ROOT)}`\n\n")
        handle.write(
            "The first run is paired-end Illumina only, sets --keep_phix true for this bounded first pass, uses MEGAHIT plus MetaBAT2, "
            "and skips optional ALE, SPAdes, MaxBin2, extra binners, Prokka, GTDB-Tk, BUSCO, CheckM, CheckM2, and virus identification.\n\n"
        )
        handle.write("## Scoring Gate\n\n")
        handle.write(
            "After nf-core/mag completes, score assemblies and bins by aligning contigs/bin FASTAs to the 26 recorded reference FASTAs. "
            "Report assigned contig bp, expected-organism detection, dominant reference per bin, bin bp-purity, and reference-recovery proxy. "
            "Do not call this formal AMBER, MIMAG, CheckM, GTDB-Tk, BUSCO, or CAT validation.\n\n"
        )
        handle.write("## Limitations\n\n")
        handle.write("- No CAMI-format binning truth file was identified for MBARC26.\n")
        handle.write("- Assembly accessions are not required for this first reference-alignment plan and are left blank in the manifest.\n")
        handle.write("- PacBio data are small but deferred to a separate hybrid run to keep the first validation interpretation clean.\n")
        handle.write("- SRR6392275 sequin-spike data are excluded because they are not the 2016 primary MBARC26 descriptor run.\n")


def build_summary(args: argparse.Namespace, reads: list[dict[str, object]], references: list[dict[str, object]], started: str) -> dict[str, object]:
    selected = [row for row in reads if row["selected_for_run"]]
    optional = [row for row in reads if not row["selected_for_run"]]
    selected_bytes = sum(int(row["bytes"]) for row in selected)
    optional_bytes = sum(int(row["bytes"]) for row in optional)
    reference_expected_bp = sum(int(row["expected_genome_size"]) for row in references)
    missing_download_bytes = 0
    if args.download_reads:
        missing_download_bytes += sum(int(row["bytes"]) for row in selected if not Path(str(row["local_path"])).exists())
    workspace_before = workspace_usage_gb(ROOT)
    projected_download = round(workspace_before + missing_download_bytes / (1024**3), 3)
    projected_run = round(workspace_before + EXPECTED_FIRST_RUN_DISK_GB, 3)
    status = candidate_status(reads)
    return {
        "status": status,
        "started_utc": started,
        "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project_id": PROJECT_ID,
        "article_url": ARTICLE_URL,
        "article_xml_url": ARTICLE_XML_URL,
        "doi": ARTICLE_DOI,
        "ena_project_url": ENA_PROJECT_URL,
        "workspace_gb_before": workspace_before,
        "workspace_cap_gb": args.max_workspace_gb,
        "projected_workspace_stop_gate_gb": args.max_projected_workspace_gb,
        "projected_workspace_after_requested_downloads_gb": projected_download,
        "projected_workspace_after_first_run_gb": projected_run,
        "selected_illumina_download_gib": gi_bytes(selected_bytes),
        "optional_pacbio_download_gib": gi_bytes(optional_bytes),
        "expected_first_run_disk_gb": EXPECTED_FIRST_RUN_DISK_GB,
        "run_buffer_gb": RUN_BUFFER_GB,
        "reference_count": len(references),
        "reference_expected_genome_bp": reference_expected_bp,
        "reference_expected_genome_mib": round(reference_expected_bp / (1024**2), 3),
        "selected_read_count": len(selected),
        "optional_read_count": len(optional),
        "primary_reads_present": sum(1 for row in selected if row["exists"]),
        "primary_reads_md5_ok": sum(1 for row in selected if row.get("md5_matches")),
        "references_present": sum(1 for row in references if row["exists"]),
        "samplesheet": str(SAMPLESHEET),
        "samplesheet_exists": SAMPLESHEET.exists(),
        "download_command": str(DOWNLOAD_COMMAND),
        "run_command": str(RUN_COMMAND),
        "score_command": str(SCORE_COMMAND),
        "reference_manifest": str(REFERENCE_MANIFEST),
        "read_manifest": str(READ_MANIFEST),
        "download_reads": args.download_reads,
        "download_references": args.download_references,
        "write_samplesheet": args.write_samplesheet,
        "write_run_command": args.write_run_command,
        "write_score_command": args.write_score_command,
        "read_downloader": args.read_downloader,
        "aria2c_available": shutil.which("aria2c") is not None,
    }


def main() -> int:
    args = parse_args()
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for directory in [REPORT_DIR, INPUT_DIR, READ_DIR, REFERENCE_DIR, SHEET_DIR, RUN_DIR]:
        directory.mkdir(parents=True, exist_ok=True)

    reads = read_entries()
    references = reference_entries()
    action_requested = args.download_reads or args.download_references or args.write_samplesheet
    summary = build_summary(args, reads, references, started)
    if action_requested:
        check_disk_gate(summary, args)

    try:
        if args.download_reads:
            selected = [row for row in reads if row["selected_for_run"]]
            workers = max(1, args.download_workers)
            use_aria2 = should_use_aria2(args)
            downloader_name = "aria2c" if use_aria2 else "python"
            print(f"Downloading primary reads with {workers} parallel workers via {downloader_name}", flush=True)
            if workers == 1 or len(selected) == 1:
                for row in selected:
                    if use_aria2:
                        download_read_aria2(row, args.force)
                    else:
                        download_read(row, args.timeout, args.retries, args.force)
            else:
                with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
                    if use_aria2:
                        futures = [executor.submit(download_read_aria2, row, args.force) for row in selected]
                    else:
                        futures = [executor.submit(download_read, row, args.timeout, args.retries, args.force) for row in selected]
                    for future in concurrent.futures.as_completed(futures):
                        future.result()
            refresh_entries(reads, references)

        if args.download_references:
            workers = max(1, args.reference_workers)
            print(f"Downloading references with {workers} parallel workers", flush=True)
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
                futures = [executor.submit(download_reference, row, args.timeout, args.retries, args.force) for row in references]
                for future in concurrent.futures.as_completed(futures):
                    future.result()
            refresh_entries(reads, references)

        if not args.no_write_command_files:
            write_download_command(args.force)
            write_run_command(args.force or args.write_run_command)
            write_score_command(args.force or args.write_score_command)

        if args.write_samplesheet:
            write_samplesheet(reads, args.force)
            refresh_entries(reads, references)

    except Exception as error:
        refresh_entries(reads, references)
        summary = build_summary(args, reads, references, started)
        summary["status"] = "FAIL"
        summary["error"] = str(error)
        write_manifests(reads, references)
        write_reports(reads, references, summary)
        if args.json:
            print(json.dumps(summary, indent=2))
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    refresh_entries(reads, references)
    write_manifests(reads, references)
    summary = build_summary(args, reads, references, started)
    if args.update_registry:
        update_registry(reads, summary)
    write_reports(reads, references, summary)

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"Status: {summary['status']}")
        print(f"Primary Illumina download: {summary['selected_illumina_download_gib']} GiB")
        print(f"Projected workspace after first run: {summary['projected_workspace_after_first_run_gb']} GB")
        print(f"Reference manifest: {REFERENCE_MANIFEST}")
        print(f"Read manifest: {READ_MANIFEST}")
        print(f"Audit report: {SUMMARY_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Prepare a bounded shared Kraken2/Bracken database sheet for taxprofiler.

The current starter option is Ben Langmead's PlusPF-16 Kraken2/Bracken
database from 2026-02-26. It is broad enough for first-pass shotgun
taxonomic profiling without pulling a full production-scale database into
this workspace.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT_DIR = Path(__file__).resolve().parents[1]
DB_KEY = "pluspf-16"
DB_SLUG = "pluspf_16_2026-02-26"
DB_NAME = "PlusPF-16 Kraken2/Bracken"
SOURCE_PAGE = "https://benlangmead.github.io/aws-indexes/k2"
ARCHIVE_URL = "https://genome-idx.s3.amazonaws.com/kraken/k2_pluspf_16_GB_20260226.tar.gz"
MD5_URL = "https://genome-idx.s3.amazonaws.com/kraken/pluspf_16_GB_20260226/pluspf_16_GB.md5"
INSPECT_URL = "https://genome-idx.s3.amazonaws.com/kraken/pluspf_16_GB_20260226/inspect.txt"
LIBRARY_REPORT_URL = "https://genome-idx.s3.amazonaws.com/kraken/pluspf_16_GB_20260226/library_report.tsv"
ARCHIVE_NAME = "k2_pluspf_16_GB_20260226.tar.gz"
EXPECTED_ARCHIVE_BYTES = 11_981_344_174
EXPECTED_ARCHIVE_MD5 = "53b5d2a70d3f98b7b714073e03c4d438"
EXPECTED_EXTRACTED_BYTES = 14_900_000_000
MIN_FREE_SAFETY_BYTES = 10 * 1024**3
KRAKEN_REQUIRED = ("hash.k2d", "opts.k2d", "taxo.k2d")
BRACKEN_REQUIRED = ("database150mers.kmer_distrib",)
DATABASE_SHEET_COLUMNS = ["tool", "db_name", "db_params", "db_type", "db_path"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Plan, download, verify, extract, and write a shared nf-core/taxprofiler "
            "database sheet for a bounded Kraken2/Bracken starter database."
        )
    )
    parser.add_argument(
        "--download",
        choices=[DB_KEY],
        help="Download the selected database archive and small provenance files.",
    )
    parser.add_argument("--verify", action="store_true", help="Verify archive and extracted-file checksums when available.")
    parser.add_argument("--extract", action="store_true", help="Extract the downloaded archive into 03_databases.")
    parser.add_argument("--write-sheet", action="store_true", help="Write 03_databases/taxprofiler/<database>_databases.csv.")
    parser.add_argument("--force", action="store_true", help="Overwrite generated files owned by this script where safe.")
    parser.add_argument(
        "--max-workspace-gb",
        type=int,
        default=500,
        help="Refuse large actions when projected workspace usage reaches this cap.",
    )
    parser.add_argument("--retries", type=int, default=3, help="Network retry count for downloads.")
    parser.add_argument("--plan", action="store_true", help="Print the preparation plan without downloading or extracting.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def paths() -> dict[str, Path]:
    base = ROOT_DIR / "03_databases" / "kraken2" / DB_SLUG
    return {
        "base": base,
        "archive_dir": base / "archive",
        "archive": base / "archive" / ARCHIVE_NAME,
        "db_dir": base / "db",
        "provenance": base / "provenance",
        "md5": base / "provenance" / "pluspf_16_GB.md5",
        "inspect": base / "provenance" / "inspect.txt",
        "library_report": base / "provenance" / "library_report.tsv",
        "manifest": base / "provenance" / "download_manifest.tsv",
        "verification": base / "provenance" / "verification.json",
        "readme": base / "README.md",
        "sheet_dir": ROOT_DIR / "03_databases" / "taxprofiler",
        "sheet": ROOT_DIR / "03_databases" / "taxprofiler" / f"{DB_SLUG}_databases.csv",
        "inventory": ROOT_DIR / "03_databases" / "external_database_inventory.tsv",
    }


def human_bytes(value: int | None) -> str:
    if value is None:
        return "unknown"
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    amount = float(value)
    for unit in units:
        if amount < 1024 or unit == units[-1]:
            return f"{amount:.1f} {unit}" if unit != "B" else f"{int(amount)} B"
        amount /= 1024
    return f"{value} B"


def directory_size(path: Path) -> int:
    if not path.exists():
        return 0
    result = subprocess.run(["du", "-sb", str(path)], check=True, capture_output=True, text=True)
    return int(result.stdout.split()[0])


def workspace_size() -> int:
    return directory_size(ROOT_DIR)


def disk_free() -> int:
    return shutil.disk_usage(ROOT_DIR).free


def ensure_under_cap(max_workspace_gb: int, projected_extra: int = 0) -> None:
    current = workspace_size()
    cap = max_workspace_gb * 1024**3
    projected = current + projected_extra
    if current >= cap:
        raise RuntimeError(f"Workspace is already {human_bytes(current)}, at or above the {max_workspace_gb} GB cap.")
    if projected >= cap:
        raise RuntimeError(
            f"Projected workspace usage would be {human_bytes(projected)}, at or above the {max_workspace_gb} GB cap."
        )
    if disk_free() < projected_extra + MIN_FREE_SAFETY_BYTES:
        raise RuntimeError(
            "Not enough free disk for requested action plus a 10 GiB safety margin: "
            f"free={human_bytes(disk_free())}, needed={human_bytes(projected_extra + MIN_FREE_SAFETY_BYTES)}."
        )


def url_size(url: str, retries: int) -> tuple[int | None, str | None]:
    last_error = ""
    for attempt in range(1, retries + 1):
        try:
            request = Request(url, method="HEAD", headers={"User-Agent": "metagenome-workspace/1.0"})
            with urlopen(request, timeout=30) as response:
                length = response.headers.get("Content-Length")
                modified = response.headers.get("Last-Modified")
                return (int(length) if length and length.isdigit() else None, modified)
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            last_error = str(exc)
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"Could not reach {url}: {last_error}")


def download_file(url: str, destination: Path, *, expected_bytes: int | None, force: bool, retries: int) -> None:
    if destination.exists() and not force:
        print(f"Already exists, not downloading: {destination}")
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = destination.with_suffix(destination.suffix + ".part")
    if tmp_path.exists():
        tmp_path.unlink()
    last_error = ""
    for attempt in range(1, retries + 1):
        try:
            request = Request(url, headers={"User-Agent": "metagenome-workspace/1.0"})
            with urlopen(request, timeout=60) as response, tmp_path.open("wb") as handle:
                copied = 0
                last_report = 0
                while True:
                    chunk = response.read(8 * 1024 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    copied += len(chunk)
                    if expected_bytes and copied - last_report >= 512 * 1024 * 1024:
                        print(f"Downloaded {human_bytes(copied)} / {human_bytes(expected_bytes)}", flush=True)
                        last_report = copied
            if expected_bytes and tmp_path.stat().st_size != expected_bytes:
                raise RuntimeError(
                    f"Downloaded size mismatch for {destination.name}: "
                    f"{tmp_path.stat().st_size} != {expected_bytes}"
                )
            tmp_path.replace(destination)
            print(f"Downloaded: {destination}")
            return
        except (HTTPError, URLError, TimeoutError, OSError, RuntimeError) as exc:
            last_error = str(exc)
            if tmp_path.exists():
                tmp_path.unlink()
            if attempt < retries:
                print(f"Download attempt {attempt} failed for {url}: {last_error}", file=sys.stderr)
                time.sleep(5 * attempt)
    raise RuntimeError(f"Failed to download {url}: {last_error}")


def parse_md5_file(path: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    if not path.exists():
        return hashes
    with path.open() as handle:
        for line in handle:
            parts = line.strip().split()
            if len(parts) >= 2 and len(parts[0]) == 32:
                hashes[Path(parts[1]).name] = parts[0].lower()
    return hashes


def md5sum(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256sum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_db_root(db_dir: Path) -> Path | None:
    candidates = [db_dir]
    if db_dir.exists():
        candidates.extend(path.parent for path in db_dir.rglob("hash.k2d"))
    for candidate in candidates:
        if all((candidate / name).exists() for name in KRAKEN_REQUIRED):
            return candidate
    return None


def verify_assets() -> dict[str, object]:
    p = paths()
    if not p["archive"].exists():
        raise RuntimeError(f"Archive not found; run --download first: {p['archive']}")
    expected = parse_md5_file(p["md5"])
    if ARCHIVE_NAME not in expected:
        expected[ARCHIVE_NAME] = EXPECTED_ARCHIVE_MD5
    db_root = find_db_root(p["db_dir"])
    checks: list[dict[str, object]] = []
    failures: list[str] = []

    def check_one(name: str, candidate: Path) -> None:
        if not candidate.exists():
            checks.append({"file": name, "path": str(candidate), "status": "MISSING"})
            return
        expected_md5 = expected.get(name)
        actual_md5 = md5sum(candidate)
        status = "PASS" if expected_md5 == actual_md5 else "FAIL"
        if status == "FAIL":
            failures.append(f"{name}: expected {expected_md5}, got {actual_md5}")
        checks.append(
            {
                "file": name,
                "path": str(candidate),
                "status": status,
                "bytes": candidate.stat().st_size,
                "md5": actual_md5,
                "expected_md5": expected_md5,
            }
        )

    check_one(ARCHIVE_NAME, p["archive"])
    for name in ("inspect.txt", "library_report.tsv"):
        if name in expected:
            check_one(name, p["provenance"] / name)
    if db_root:
        for name in sorted(expected):
            if name == ARCHIVE_NAME or name in {"inspect.txt", "library_report.tsv"}:
                continue
            candidate = db_root / name
            if candidate.exists():
                check_one(name, candidate)

    required_missing = []
    for name in KRAKEN_REQUIRED + BRACKEN_REQUIRED:
        if not db_root or not (db_root / name).exists():
            required_missing.append(name)
    status = "PASS" if not failures else "FAIL"
    if required_missing and p["archive"].exists():
        status = "PARTIAL" if status == "PASS" else status
    result = {
        "database": DB_SLUG,
        "checked_at": now_utc(),
        "status": status,
        "db_root": str(db_root) if db_root else "",
        "required_missing": required_missing,
        "checks": checks,
        "failures": failures,
    }
    p["provenance"].mkdir(parents=True, exist_ok=True)
    with p["verification"].open("w") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    if failures:
        raise RuntimeError("Checksum verification failed: " + "; ".join(failures))
    return result


def safe_extract(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    dest_resolved = destination.resolve()
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            target = (destination / member.name).resolve()
            if not str(target).startswith(str(dest_resolved) + os.sep) and target != dest_resolved:
                raise RuntimeError(f"Unsafe archive path: {member.name}")
            try:
                tar.extract(member, destination, filter="data")
            except TypeError:
                tar.extract(member, destination)
    print(f"Extracted archive to: {destination}")


def write_database_sheet() -> Path:
    p = paths()
    db_root = find_db_root(p["db_dir"])
    if not db_root:
        raise RuntimeError(f"Cannot write database sheet; no Kraken2 DB root found under {p['db_dir']}.")
    missing = [name for name in KRAKEN_REQUIRED + BRACKEN_REQUIRED if not (db_root / name).exists()]
    if missing:
        raise RuntimeError(f"Cannot write database sheet; missing required files in {db_root}: {', '.join(missing)}")
    p["sheet_dir"].mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "tool": "kraken2",
            "db_name": DB_SLUG,
            "db_params": "--quick",
            "db_type": "short",
            "db_path": str(db_root.resolve()),
        },
        {
            "tool": "bracken",
            "db_name": f"{DB_SLUG}_species_r150",
            "db_params": ";-r 150 -l S",
            "db_type": "short",
            "db_path": str(db_root.resolve()),
        },
    ]
    with p["sheet"].open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=DATABASE_SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote database sheet: {p['sheet']}")
    return p["sheet"]


def write_manifest(downloaded: list[Path]) -> None:
    p = paths()
    p["provenance"].mkdir(parents=True, exist_ok=True)
    with p["manifest"].open("w", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["timestamp", "database", "source_url", "local_path", "bytes", "sha256"],
            delimiter="\t",
        )
        writer.writeheader()
        url_by_name = {
            ARCHIVE_NAME: ARCHIVE_URL,
            "pluspf_16_GB.md5": MD5_URL,
            "inspect.txt": INSPECT_URL,
            "library_report.tsv": LIBRARY_REPORT_URL,
        }
        for path in downloaded:
            writer.writerow(
                {
                    "timestamp": now_utc(),
                    "database": DB_SLUG,
                    "source_url": url_by_name.get(path.name, ""),
                    "local_path": str(path),
                    "bytes": path.stat().st_size if path.exists() else 0,
                    "sha256": sha256sum(path) if path.exists() else "",
                }
            )


def append_inventory(status: str, action: str, notes: str) -> None:
    p = paths()
    p["inventory"].parent.mkdir(parents=True, exist_ok=True)
    needs_header = not p["inventory"].exists() or p["inventory"].stat().st_size == 0
    with p["inventory"].open("a", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["timestamp", "asset_type", "status", "path", "size", "action", "notes"],
            delimiter="\t",
        )
        if needs_header:
            writer.writeheader()
        writer.writerow(
            {
                "timestamp": now_utc(),
                "asset_type": "kraken2_bracken_pluspf_16",
                "status": status,
                "path": str(p["base"]),
                "size": human_bytes(directory_size(p["base"])),
                "action": action,
                "notes": notes,
            }
        )


def write_readme() -> None:
    p = paths()
    p["base"].mkdir(parents=True, exist_ok=True)
    content = f"""# {DB_NAME}

Workspace database slug: `{DB_SLUG}`

Source page: {SOURCE_PAGE}

Archive URL: {ARCHIVE_URL}

Upstream build date encoded in filename: 2026-02-26.

This is a bounded Kraken2/Bracken PlusPF-16 database intended as a pragmatic
starter database for first-pass shotgun taxonomic profiling. It is broader than
the Zymo positive-control database but is still capped and should not be treated
as a final publication database without reviewing unclassified reads, expected
taxa, known contaminants, and whether a larger or more domain-specific database
is biologically justified.

The generated nf-core/taxprofiler database sheet is:

```text
03_databases/taxprofiler/{DB_SLUG}_databases.csv
```

Recommended first-pass flags:

```bash
--run_kraken2 --run_bracken
```

Bracken rows use read length 150 and species-level output by default. Change
this only when project read length or biological question requires a different
setting, and write a project-specific database sheet rather than editing this
shared sheet in place.
"""
    p["readme"].write_text(content)


def print_plan(retries: int, max_workspace_gb: int) -> None:
    p = paths()
    archive_exists = p["archive"].exists()
    db_root = find_db_root(p["db_dir"])
    remote_error = ""
    try:
        remote_size, modified = url_size(ARCHIVE_URL, retries)
    except RuntimeError as exc:
        remote_size, modified = EXPECTED_ARCHIVE_BYTES, None
        remote_error = str(exc)
    projected_extra = 0
    if not archive_exists:
        projected_extra += remote_size or EXPECTED_ARCHIVE_BYTES
    if not db_root:
        projected_extra += EXPECTED_EXTRACTED_BYTES
    plan = {
        "database": DB_SLUG,
        "source_page": SOURCE_PAGE,
        "archive_url": ARCHIVE_URL,
        "archive_path": str(p["archive"]),
        "archive_exists": archive_exists,
        "remote_archive_bytes": remote_size,
        "remote_last_modified": modified,
        "remote_error": remote_error,
        "expected_archive_md5": EXPECTED_ARCHIVE_MD5,
        "db_root": str(db_root) if db_root else "",
        "database_sheet": str(p["sheet"]),
        "workspace_size": human_bytes(workspace_size()),
        "free_disk": human_bytes(disk_free()),
        "projected_extra": human_bytes(projected_extra),
        "max_workspace_gb": max_workspace_gb,
        "next_command": (
            f"python3 09_scripts/06_prepare_taxprofiler_database.py --download {DB_KEY} "
            "--verify --extract --write-sheet"
        ),
    }
    print(json.dumps(plan, indent=2, sort_keys=True))


def run_actions(args: argparse.Namespace) -> int:
    p = paths()
    action_requested = bool(args.download or args.verify or args.extract or args.write_sheet)
    if args.plan or not action_requested:
        print_plan(args.retries, args.max_workspace_gb)
        return 0

    downloaded: list[Path] = []
    projected_extra = 0
    if args.download and not p["archive"].exists():
        projected_extra += EXPECTED_ARCHIVE_BYTES
    if args.extract and not find_db_root(p["db_dir"]):
        projected_extra += EXPECTED_EXTRACTED_BYTES
    ensure_under_cap(args.max_workspace_gb, projected_extra)

    if args.download:
        print(f"Preparing {DB_NAME} in {p['base']}")
        for url, destination, expected_bytes in (
            (MD5_URL, p["md5"], None),
            (INSPECT_URL, p["inspect"], None),
            (LIBRARY_REPORT_URL, p["library_report"], None),
            (ARCHIVE_URL, p["archive"], EXPECTED_ARCHIVE_BYTES),
        ):
            before_exists = destination.exists()
            download_file(url, destination, expected_bytes=expected_bytes, force=args.force, retries=args.retries)
            if destination.exists() and (args.force or not before_exists):
                downloaded.append(destination)
        manifest_files = [p["md5"], p["inspect"], p["library_report"], p["archive"]]
        if downloaded or all(path.exists() for path in manifest_files):
            write_manifest([path for path in manifest_files if path.exists()])
        append_inventory("DOWNLOADED", "download_pluspf_16", "Downloaded archive and provenance files or reused existing files.")

    if args.verify:
        result = verify_assets()
        print(f"Verification status: {result['status']}")
        append_inventory(str(result["status"]), "verify_pluspf_16", f"Checksum report: {p['verification']}")

    if args.extract:
        if not p["archive"].exists():
            raise RuntimeError(f"Archive not found; run --download first: {p['archive']}")
        if find_db_root(p["db_dir"]) and not args.force:
            print(f"Database files already exist under {p['db_dir']}; not extracting again.")
        else:
            safe_extract(p["archive"], p["db_dir"])
        append_inventory("EXTRACTED", "extract_pluspf_16", "Extracted Kraken2/Bracken database files into workspace.")
        if args.verify:
            result = verify_assets()
            print(f"Post-extraction verification status: {result['status']}")
            append_inventory(str(result["status"]), "verify_extracted_pluspf_16", f"Checksum report: {p['verification']}")

    if args.write_sheet:
        sheet = write_database_sheet()
        append_inventory("SHEET_READY", "write_taxprofiler_database_sheet", f"Shared taxprofiler database sheet: {sheet}")

    write_readme()
    return 0


def main() -> int:
    args = parse_args()
    try:
        return run_actions(args)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

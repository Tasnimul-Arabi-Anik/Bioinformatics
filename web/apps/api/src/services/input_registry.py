from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from services.storage_guard import safe_join


class InputRegistrationError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


ALLOWED_EXTENSIONS = {
    ".fastq",
    ".fq",
    ".fastq.gz",
    ".fq.gz",
    ".fasta",
    ".fa",
    ".fna",
    ".faa",
    ".gff",
    ".gff3",
    ".gbk",
    ".csv",
    ".tsv",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
}

ALLOWED_FILE_KINDS = {"fastq", "fasta", "assembly", "annotation", "metadata", "samplesheet", "other"}
MAX_UPLOAD_BYTES = int(os.environ.get("BIOWEB_MAX_UPLOAD_BYTES", str(5 * 1024 * 1024 * 1024)))
CHUNK_SIZE = 1024 * 1024


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _manifest_path(project_root: Path) -> Path:
    path = safe_join(project_root, "inputs", "manifests", "input_files.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _normalized_extension(original_filename: str) -> str:
    lower = original_filename.lower()
    for suffix in sorted(ALLOWED_EXTENSIONS, key=len, reverse=True):
        if lower.endswith(suffix):
            return suffix
    raise InputRegistrationError("Unsupported file extension", 400)


def _validate_original_filename(original_filename: str) -> None:
    if "\\x00" in original_filename:
        raise InputRegistrationError("Invalid filename", 400)
    if Path(original_filename).name != original_filename or "/" in original_filename or "\\" in original_filename:
        raise InputRegistrationError("Filename must not contain path components", 400)
    if original_filename in {".", ".."} or not original_filename.strip():
        raise InputRegistrationError("Invalid filename", 400)


def _validate_file_kind(file_kind: str) -> str:
    clean = file_kind.strip().lower()
    if clean not in ALLOWED_FILE_KINDS:
        raise InputRegistrationError("Unsupported file kind", 400)
    return clean


def _validate_checksum(checksum_sha256: str | None) -> str | None:
    if checksum_sha256 is None or checksum_sha256 == "":
        return None
    clean = checksum_sha256.lower()
    if not re.fullmatch(r"[0-9a-f]{64}", clean):
        raise InputRegistrationError("checksum_sha256 must be a 64-character hex digest", 400)
    return clean


def _validate_source_uri(source_uri: str | None) -> str | None:
    if source_uri is None or source_uri == "":
        return None
    if source_uri.startswith("file:") or source_uri.startswith("/") or ".." in Path(source_uri).parts:
        raise InputRegistrationError("source_uri must not be a local filesystem path", 400)
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", source_uri):
        raise InputRegistrationError("source_uri must be an external URI with a scheme", 400)
    return source_uri


def _stored_relative_path(storage_mode: str, extension: str, input_id: str) -> str:
    folder = "uploaded" if storage_mode == "uploaded" else "linked"
    return f"inputs/{folder}/{input_id}{extension}"


def _write_record(project_root: Path, record: dict) -> None:
    path = _manifest_path(project_root)
    with path.open("a") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def list_input_records(project_root: Path) -> list[dict]:
    path = _manifest_path(project_root)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def register_input_metadata(
    project_root: Path,
    user_id: str,
    original_filename: str,
    file_kind: str,
    size_bytes: int,
    checksum_sha256: str | None = None,
    storage_mode: str = "uploaded",
    source_uri: str | None = None,
) -> dict:
    _validate_original_filename(original_filename)
    extension = _normalized_extension(original_filename)
    clean_kind = _validate_file_kind(file_kind)
    clean_checksum = _validate_checksum(checksum_sha256)
    clean_source_uri = _validate_source_uri(source_uri)
    if size_bytes < 0:
        raise InputRegistrationError("size_bytes must be non-negative", 400)
    if size_bytes > MAX_UPLOAD_BYTES:
        raise InputRegistrationError("Input exceeds configured upload size limit", 413)
    if storage_mode not in {"uploaded", "linked"}:
        raise InputRegistrationError("Unsupported storage mode", 400)
    if storage_mode == "linked" and not clean_source_uri:
        raise InputRegistrationError("linked inputs require a non-local source_uri", 400)
    input_id = f"input_{uuid4().hex[:16]}"
    rel_path = _stored_relative_path(storage_mode, extension, input_id)
    record = {
        "id": input_id,
        "original_filename": original_filename,
        "stored_relative_path": rel_path,
        "file_kind": clean_kind,
        "size_bytes": size_bytes,
        "checksum_sha256": clean_checksum,
        "source_uri": clean_source_uri,
        "validation_status": "REGISTERED_METADATA_ONLY",
        "storage_mode": storage_mode,
        "created_by": user_id,
        "created_at": _utc_now(),
        "storage_contract_version": "2026-07-07",
    }
    _write_record(project_root, record)
    return record


def write_uploaded_file(project_root: Path, user_id: str, original_filename: str, file_kind: str, fileobj) -> dict:
    _validate_original_filename(original_filename)
    extension = _normalized_extension(original_filename)
    clean_kind = _validate_file_kind(file_kind)
    input_id = f"input_{uuid4().hex[:16]}"
    rel_path = _stored_relative_path("uploaded", extension, input_id)
    target = safe_join(project_root, rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    hasher = hashlib.sha256()
    size = 0
    try:
        with target.open("wb") as handle:
            while True:
                chunk = fileobj.read(CHUNK_SIZE)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise InputRegistrationError("Input exceeds configured upload size limit", 413)
                hasher.update(chunk)
                handle.write(chunk)
    except Exception:
        if target.exists():
            target.unlink()
        raise
    record = {
        "id": input_id,
        "original_filename": original_filename,
        "stored_relative_path": rel_path,
        "file_kind": clean_kind,
        "size_bytes": size,
        "checksum_sha256": hasher.hexdigest(),
        "source_uri": None,
        "validation_status": "PASS",
        "storage_mode": "uploaded",
        "created_by": user_id,
        "created_at": _utc_now(),
        "storage_contract_version": "2026-07-07",
    }
    _write_record(project_root, record)
    return record

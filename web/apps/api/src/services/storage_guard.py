from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

SAFE_SLUG = re.compile(r"[^a-zA-Z0-9_.-]+")
PROJECT_SUBDIRS = [
    "inputs/uploaded",
    "inputs/linked",
    "inputs/manifests",
    "metadata/samplesheets",
    "metadata/route_decisions",
    "metadata/database_decisions",
    "chats/planning",
    "chats/data",
    "chats/pipeline_runs",
    "chats/manuscript",
    "chats/figures",
    "chats/references",
    "runs",
    "outputs/tables",
    "outputs/summaries",
    "figures/source_tables",
    "figures/svg",
    "figures/pdf",
    "figures/png",
    "figures/figure_manifests",
    "figures/captions",
    "manuscript",
    "references",
    "reviewer_comments",
    "exports",
    "figures/all",
    "figures/manuscript",
    "figures/supplementary",
    "audit",
]


@dataclass(frozen=True)
class ProjectStorage:
    user_id: str
    project_id: str
    slug: str
    root: Path


def slugify(value: str) -> str:
    text = SAFE_SLUG.sub("-", value.strip().lower()).strip(".-_")
    return text[:64] or "project"


def opaque_user_dir(user_id: str) -> str:
    if user_id.startswith("user_") and re.fullmatch(r"[a-zA-Z0-9_.-]+", user_id):
        return user_id
    digest = hashlib.sha256(user_id.encode("utf-8")).hexdigest()[:16]
    return f"user_{digest}"


def ensure_within_root(root: Path, candidate: Path) -> Path:
    resolved_root = root.resolve()
    resolved_candidate = candidate.resolve()
    if resolved_candidate != resolved_root and resolved_root not in resolved_candidate.parents:
        raise ValueError(f"Path escapes project root: {candidate}")
    return resolved_candidate


def safe_join(root: Path, *parts: str) -> Path:
    candidate = root.joinpath(*parts)
    return ensure_within_root(root, candidate)


def create_project_layout(projects_root: Path, user_id: str, title: str, slug: str | None = None) -> ProjectStorage:
    clean_slug = slugify(slug or title)
    project_id = f"project_{clean_slug}_{uuid.uuid4().hex[:10]}"
    user_dir = opaque_user_dir(user_id)
    root = projects_root / user_dir / project_id
    root.mkdir(parents=True, exist_ok=False)
    for rel in PROJECT_SUBDIRS:
        safe_join(root, rel).mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    manifest = {
        "project_id": project_id,
        "title": title,
        "slug": clean_slug,
        "user_dir": user_dir,
        "storage_path": str(root),
        "created_at": now,
        "storage_contract_version": "2026-07-07",
    }
    (root / "project_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (root / "permissions.json").write_text(json.dumps({"owner_user_id": user_id, "members": [user_id]}, indent=2) + "\n")
    (root / "project.yaml").write_text(f"project_id: {project_id}\ntitle: {json.dumps(title)}\ncreated_at: {now}\n")
    (root / "audit" / "events.jsonl").write_text("")
    (root / "audit" / "provenance.jsonl").write_text("")
    return ProjectStorage(user_id=user_id, project_id=project_id, slug=clean_slug, root=root)

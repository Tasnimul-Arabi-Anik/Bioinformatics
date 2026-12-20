from __future__ import annotations

from pathlib import Path

from services.route_registry import list_supported_routes

REPO_ROOT = next((p for p in Path(__file__).resolve().parents if (p / "docs/reviewer_start_here.md").is_file()), Path("/test-repo"))
MAX_SNIPPET_CHARS = 4000

CONTEXT_SOURCES = [
    ("repo", "docs/reviewer_start_here.md"),
    ("repo", "docs/public_release_safety.md"),
    ("wgs", "wgs/docs/future_agent_quickstart.md"),
    ("wgs", "wgs/08_reports/workspace_readiness/route_validation_status.md"),
    ("wgs", "wgs/01_metadata/_workspace_capabilities/wgs_biological_question_matrix.tsv"),
    ("metagenome", "metagenome/docs/future_agent_quickstart.md"),
    ("metagenome", "metagenome/01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv"),
    ("phagegenomics", "phagegenomics/README.md"),
]

BLOCKED_PARTS = {"00_raw", "02_samplesheets", "07_results", "10_logs", "work", ".nextflow", "03_databases", "04_workflows", "node_modules", ".venv"}


def _safe_public_source(rel_path: str) -> Path | None:
    parts = set(Path(rel_path).parts)
    if parts & BLOCKED_PARTS:
        return None
    path = (REPO_ROOT / rel_path).resolve()
    try:
        path.relative_to(REPO_ROOT)
    except ValueError:
        return None
    if not path.is_file():
        return None
    return path


def _snippet(path: Path) -> str:
    text = path.read_text(errors="replace")
    if len(text) > MAX_SNIPPET_CHARS:
        return text[:MAX_SNIPPET_CHARS].rstrip() + "\n[truncated]"
    return text


def build_context_pack(project: dict | None = None) -> dict:
    sources = []
    for workspace, rel_path in CONTEXT_SOURCES:
        path = _safe_public_source(rel_path)
        if path is None:
            continue
        sources.append({"workspace": workspace, "path": rel_path, "snippet": _snippet(path)})
    return {
        "context_pack_version": "2026-07-07.m2",
        "project": project or {},
        "supported_routes": list_supported_routes(),
        "sources": sources,
        "blocked_parts": sorted(BLOCKED_PARTS),
        "limitations": [
            "Compact public-safe context only; large results, logs, raw data, databases, and workflow caches are intentionally excluded.",
            "Route status is advisory until the selected workspace assertion has passed for a project-specific run.",
        ],
    }

from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

from services.audit_log import append_event
from services.context_pack import build_context_pack
from services.input_registry import InputRegistrationError, register_input_metadata
from services.mock_store import store
from services.route_registry import get_route, list_supported_routes
from services.storage_guard import create_project_layout, safe_join


class ToolInvocationError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


PROHIBITED_TOOL_NAMES = {
    "shell.run_anything",
    "filesystem.write_anywhere",
    "pipeline.run_arbitrary_command",
    "git.commit_private_data",
    "git.push_without_review",
    "delete_project",
    "delete_database",
}

TOOL_DEFINITIONS = [
    {
        "name": "project.create",
        "description": "Create a project record and safe storage layout under the configured projects root.",
        "mode": "write",
        "requires_project": False,
        "confirmation_required": True,
        "input_schema": {"type": "object", "required": ["title"], "properties": {"title": {"type": "string"}, "slug": {"type": "string"}, "domain": {"type": "string"}}},
    },
    {
        "name": "project.get_context_pack",
        "description": "Return compact public-safe project and workspace context for assistant planning.",
        "mode": "read",
        "requires_project": True,
        "confirmation_required": False,
        "input_schema": {"type": "object", "properties": {}},
    },

    {
        "name": "storage.register_input_file",
        "description": "Register a validated uploaded or external input metadata record under project storage. Does not read arbitrary local paths.",
        "mode": "write",
        "requires_project": True,
        "confirmation_required": True,
        "input_schema": {
            "type": "object",
            "required": ["original_filename", "file_kind", "size_bytes"],
            "properties": {
                "original_filename": {"type": "string"},
                "file_kind": {"type": "string"},
                "size_bytes": {"type": "integer"},
                "checksum_sha256": {"type": "string"},
                "storage_mode": {"type": "string"},
                "source_uri": {"type": "string"},
            },
        },
    },
    {
        "name": "metadata.validate_master_metadata",
        "description": "Check whether the project master metadata file exists and has basic required columns.",
        "mode": "read",
        "requires_project": True,
        "confirmation_required": False,
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "pipeline.list_supported_routes",
        "description": "List allowlisted workspace routes known to the web platform.",
        "mode": "read",
        "requires_project": False,
        "confirmation_required": False,
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "pipeline.queue_mock_run",
        "description": "Create a mock run record for an allowlisted route. Does not execute workflow commands.",
        "mode": "write",
        "requires_project": True,
        "confirmation_required": True,
        "input_schema": {"type": "object", "required": ["route"], "properties": {"route": {"type": "string"}}},
    },
    {
        "name": "pipeline.get_run_status",
        "description": "Return the status for a mock or prepared run record owned by the project.",
        "mode": "read",
        "requires_project": True,
        "confirmation_required": False,
        "input_schema": {"type": "object", "required": ["run_id"], "properties": {"run_id": {"type": "string"}}},
    },
    {
        "name": "outputs.list",
        "description": "List indexed project outputs when an output index exists.",
        "mode": "read",
        "requires_project": True,
        "confirmation_required": False,
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "figures.list_templates",
        "description": "List manuscript figure templates available to source-table driven figure generation.",
        "mode": "read",
        "requires_project": False,
        "confirmation_required": False,
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "manuscript.get_outline",
        "description": "Return the default evidence-backed manuscript outline structure.",
        "mode": "read",
        "requires_project": True,
        "confirmation_required": False,
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "references.export_bibtex",
        "description": "Return project BibTeX content if a references.bib artifact exists.",
        "mode": "read",
        "requires_project": True,
        "confirmation_required": False,
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "audit.list_events",
        "description": "Read project audit events from events.jsonl.",
        "mode": "read",
        "requires_project": True,
        "confirmation_required": False,
        "input_schema": {"type": "object", "properties": {}},
    },
]

TOOL_BY_NAME = {tool["name"]: tool for tool in TOOL_DEFINITIONS}


def list_tool_definitions() -> list[dict]:
    return TOOL_DEFINITIONS


def projects_root() -> Path:
    return Path(os.environ.get("BIOWEB_PROJECTS_ROOT", "/mnt/storage/projects"))


def _require_tool(tool_name: str) -> dict:
    if tool_name in PROHIBITED_TOOL_NAMES:
        raise ToolInvocationError("Tool is prohibited", 403)
    tool = TOOL_BY_NAME.get(tool_name)
    if tool is None:
        raise ToolInvocationError("Unsupported tool", 404)
    return tool


def _require_confirmed(tool: dict, confirmed: bool) -> None:
    if tool.get("confirmation_required") and not confirmed:
        raise ToolInvocationError("Tool requires explicit confirmation", 409)


def _require_owned_project(project_id: str | None, user_id: str) -> dict:
    if not project_id:
        raise ToolInvocationError("Project ID is required", 400)
    project = store.projects.get(project_id)
    if not project or project.get("owner_user_id") != user_id:
        raise ToolInvocationError("Project not found", 404)
    return project


def _project_root(project_id: str) -> Path | None:
    return store.project_roots.get(project_id)


def _read_events(project_root: Path) -> list[dict]:
    path = safe_join(project_root, "audit", "events.jsonl")
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _read_output_index(project_root: Path) -> dict:
    path = safe_join(project_root, "outputs", "indexed_outputs.json")
    if not path.exists():
        return {"status": "NEEDS_INDEX", "path": str(path), "outputs": []}
    return {"status": "READY", "path": str(path), "outputs": json.loads(path.read_text())}


def _validate_master_metadata(project_root: Path) -> dict:
    path = safe_join(project_root, "metadata", "master_metadata.csv")
    if not path.exists():
        return {"status": "NEEDS_FILE", "path": str(path), "required_columns": ["sample_id"]}
    lines = path.read_text(errors="replace").splitlines()
    header = lines[0].split(",") if lines else []
    missing = [col for col in ["sample_id"] if col not in header]
    return {"status": "PASS" if not missing else "FAIL", "path": str(path), "columns": header, "missing_columns": missing}


def _figure_templates() -> list[dict]:
    return [
        {"template_id": "qc_summary_bar", "input": "sample-level QC table", "outputs": ["svg", "pdf", "png"]},
        {"template_id": "taxonomy_stacked_bar", "input": "relative-abundance table", "outputs": ["svg", "pdf", "png"]},
        {"template_id": "pangenome_presence_heatmap", "input": "gene presence/absence matrix", "outputs": ["svg", "pdf", "png"]},
        {"template_id": "amr_gene_matrix", "input": "AMR gene by isolate table", "outputs": ["svg", "pdf", "png"]},
    ]


def _manuscript_outline() -> dict:
    sections = ["outline", "introduction", "methods", "results", "discussion", "references", "supplementary"]
    return {"sections": sections, "claim_rule": "Every result claim must link to an artifact, table, figure, run, or citation."}


def _export_bibtex(project_root: Path) -> dict:
    path = safe_join(project_root, "manuscript", "references.bib")
    if not path.exists():
        return {"status": "NEEDS_REFERENCES", "path": str(path), "bibtex": ""}
    return {"status": "READY", "path": str(path), "bibtex": path.read_text()}


def invoke_tool(tool_name: str, project_id: str | None, arguments: dict, user_id: str, confirmed: bool = False) -> dict:
    tool = _require_tool(tool_name)
    _require_confirmed(tool, confirmed)
    project = None
    project_root = None
    if tool.get("requires_project"):
        project = _require_owned_project(project_id, user_id)
        project_root = _project_root(project["id"])

    audit_event_type = None
    if tool_name == "project.create":
        title = str(arguments.get("title", "")).strip()
        if not title:
            raise ToolInvocationError("title is required", 400)
        storage = create_project_layout(projects_root(), user_id, title, arguments.get("slug"))
        project = {
            "id": storage.project_id,
            "title": title,
            "slug": storage.slug,
            "domain": str(arguments.get("domain", "bacterial_wgs")),
            "status": "planning",
            "storage_path": str(storage.root),
            "owner_user_id": user_id,
        }
        store.projects[storage.project_id] = project
        store.project_roots[storage.project_id] = storage.root
        append_event(storage.root, "project.created", user_id, {"project_id": storage.project_id, "domain": project["domain"], "via": "agent_tool"})
        return {"tool_name": tool_name, "status": "PASS", "result": project, "audit_event_type": "project.created"}

    if tool_name == "project.get_context_pack":
        return {"tool_name": tool_name, "status": "PASS", "result": build_context_pack(project), "audit_event_type": None}
    if tool_name == "storage.register_input_file":
        try:
            record = register_input_metadata(
                project_root,
                user_id,
                str(arguments.get("original_filename", "")),
                str(arguments.get("file_kind", "other")),
                int(arguments.get("size_bytes", 0)),
                arguments.get("checksum_sha256"),
                str(arguments.get("storage_mode", "uploaded")),
                arguments.get("source_uri"),
            )
        except (InputRegistrationError, ValueError) as exc:
            if isinstance(exc, InputRegistrationError):
                raise ToolInvocationError(exc.detail, exc.status_code) from exc
            raise ToolInvocationError("size_bytes must be an integer", 400) from exc
        audit_event_type = "storage.input_registered"
        if project_root:
            append_event(project_root, audit_event_type, user_id, {"input_id": record["id"], "file_kind": record["file_kind"], "storage_mode": record["storage_mode"], "via": "agent_tool"})
        return {"tool_name": tool_name, "status": "PASS", "result": record, "audit_event_type": audit_event_type}
    if tool_name == "metadata.validate_master_metadata":
        return {"tool_name": tool_name, "status": "PASS", "result": _validate_master_metadata(project_root), "audit_event_type": None}
    if tool_name == "pipeline.list_supported_routes":
        return {"tool_name": tool_name, "status": "PASS", "result": {"routes": list_supported_routes()}, "audit_event_type": None}
    if tool_name == "pipeline.queue_mock_run":
        route_id = str(arguments.get("route", "")).strip()
        if get_route(route_id) is None:
            raise ToolInvocationError("Unsupported route", 400)
        run_id = f"run_mock_{uuid4().hex[:10]}"
        run = {"id": run_id, "project_id": project["id"], "route": route_id, "status": "mock_complete", "command_manifest_path": None, "run_manifest_path": None}
        store.runs[run_id] = run
        if project_root:
            audit_event_type = "pipeline.mock_run_queued"
            append_event(project_root, audit_event_type, user_id, {"run_id": run_id, "route": route_id, "via": "agent_tool"})
        return {"tool_name": tool_name, "status": "PASS", "result": run, "audit_event_type": audit_event_type}
    if tool_name == "pipeline.get_run_status":
        run_id = str(arguments.get("run_id", "")).strip()
        run = store.runs.get(run_id)
        if not run or run.get("project_id") != project["id"]:
            raise ToolInvocationError("Run not found", 404)
        return {"tool_name": tool_name, "status": "PASS", "result": run, "audit_event_type": None}
    if tool_name == "outputs.list":
        return {"tool_name": tool_name, "status": "PASS", "result": _read_output_index(project_root), "audit_event_type": None}
    if tool_name == "figures.list_templates":
        return {"tool_name": tool_name, "status": "PASS", "result": {"templates": _figure_templates()}, "audit_event_type": None}
    if tool_name == "manuscript.get_outline":
        return {"tool_name": tool_name, "status": "PASS", "result": _manuscript_outline(), "audit_event_type": None}
    if tool_name == "references.export_bibtex":
        return {"tool_name": tool_name, "status": "PASS", "result": _export_bibtex(project_root), "audit_event_type": None}
    if tool_name == "audit.list_events":
        return {"tool_name": tool_name, "status": "PASS", "result": {"events": _read_events(project_root)}, "audit_event_type": None}

    raise ToolInvocationError("Tool handler not implemented", 501)

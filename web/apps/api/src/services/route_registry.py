SUPPORTED_ROUTES = [
    {"route": "wgs.bactopia", "workspace": "wgs", "status": "technical_pass", "execution": "disabled_until_wrapper_gate"},
    {"route": "wgs.quality_taxonomy", "workspace": "wgs", "status": "technical_pass_with_limitations", "execution": "disabled_until_wrapper_gate"},
    {"route": "wgs.functional_eggnog", "workspace": "wgs", "status": "technical_pass_with_limitations", "execution": "disabled_until_wrapper_gate"},
    {"route": "wgs.bakta_annotation", "workspace": "wgs", "status": "build_up_db_repair_in_progress", "execution": "disabled_until_wrapper_gate"},
    {"route": "metagenome.taxprofiler", "workspace": "metagenome", "status": "available_via_workspace_registry", "execution": "disabled_until_wrapper_gate"},
    {"route": "metagenome.mag", "workspace": "metagenome", "status": "validation_limited", "execution": "disabled_until_wrapper_gate"},
    {"route": "phage.phageflow", "workspace": "phagegenomics", "status": "workspace_handoff", "execution": "disabled_until_wrapper_gate"},
]


def list_supported_routes() -> list[dict]:
    return SUPPORTED_ROUTES


def get_route(route_id: str) -> dict | None:
    return next((route for route in SUPPORTED_ROUTES if route["route"] == route_id), None)

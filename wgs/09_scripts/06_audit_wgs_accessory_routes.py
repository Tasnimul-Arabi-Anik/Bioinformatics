#!/usr/bin/env python3
"""Audit WGS accessory-genome route readiness without running analyses."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_readiness"
QUESTION_MATRIX = ROOT / "01_metadata" / "_workspace_capabilities" / "wgs_biological_question_matrix.tsv"
REGISTRY = ROOT / "01_metadata" / "_workspace_capabilities" / "database_tool_registry.tsv"
BACTOPIA_TOOLS = ROOT / "04_workflows" / "nextflow_home" / "assets" / "bactopia" / "bactopia" / "workflows" / "bactopia-tools"
ABRICATE_VALIDATION_JSON = DEFAULT_OUTDIR / "accessory_abricate_legacy_validation.json"
DEFENSEFINDER_VALIDATION_JSON = DEFAULT_OUTDIR / "accessory_defensefinder_validation.json"
CRISPR_MINCED_VALIDATION_JSON = DEFAULT_OUTDIR / "accessory_crispr_minced_validation.json"


DIRECT_TOOLS = {
    "abricate": Path("/home/ai-pc/miniconda3/envs/abricate_env/bin/abricate"),
    "panaroo": Path("/home/ai-pc/miniconda3/envs/panaroo_env/bin/panaroo"),
    "isescan": Path("/home/ai-pc/miniconda3/envs/isescan_env/bin/isescan.py"),
    "minced": Path("/home/ai-pc/miniconda3/envs/prokka_new/bin/minced"),
}

DATABASES = {
    "abricate_legacy": Path("/mnt/storage/db/abricate/legacy_abricate_env/current"),
    "genomad": Path("/mnt/storage/db/genomad/genomad_db_1782894523"),
    "gtdbtk_r232": Path("/mnt/storage/db/gtdbtk/r232"),
    "checkm2_v1_1_0": Path("/mnt/storage/db/checkm2/v1.1.0"),
    "busco_odb12": Path("/mnt/storage/db/busco/odb12_2026_05_22"),
    "amrfinderplus": Path("/mnt/storage/db/amrfinderplus/2025-07-16.1"),
    "defensefinder_models": Path("/mnt/storage/db/defensefinder/bactopia_v4.0.0_models"),
}

REGISTRY_ALIASES = {
    "abricate_legacy": "abricate_env_db",
    "amrfinderplus": "amrfinderplus_2025_07_16_1",
    "defensefinder_models": "defensefinder_models_2_0_2_casfinder_3_1_0",
}

TARGETS = [
    {
        "question_id": "WGS_Q009",
        "route_area": "amr_blast_screen",
        "primary_route": "Direct ABRicate, with Bactopia abricate as pipeline alternative",
        "bactopia_tools": ["abricate"],
        "direct_tools": ["abricate"],
        "databases": ["abricate_legacy"],
        "validation_applies": "abricate_legacy",
        "recommendation_if_ready": "Use Bactopia AMRFinderPlus first for AMR; use ABRicate for ResFinder/NCBI/CARD-style BLAST screening when the database and thresholds are selected.",
        "limitation": "ABRicate database age and identity/coverage thresholds strongly affect calls; genotype is not phenotype.",
    },
    {
        "question_id": "WGS_Q010",
        "route_area": "virulence_gene_screen",
        "primary_route": "Direct ABRicate VFDB/Victors or Bactopia abricate",
        "bactopia_tools": ["abricate"],
        "direct_tools": ["abricate"],
        "databases": ["abricate_legacy"],
        "validation_applies": "abricate_legacy",
        "recommendation_if_ready": "Use ABRicate VFDB/Victors only when virulence-gene presence is the selected question and thresholds are documented.",
        "limitation": "Presence of a virulence gene does not prove expression, pathogenicity, or host phenotype.",
    },
    {
        "question_id": "WGS_Q011",
        "route_area": "plasmid_screen",
        "primary_route": "Bactopia plasmidfinder or mobsuite; direct ABRicate plasmidfinder as lightweight fallback",
        "bactopia_tools": ["plasmidfinder", "mobsuite"],
        "direct_tools": ["abricate"],
        "databases": ["abricate_legacy"],
        "validation_applies": "abricate_legacy",
        "recommendation_if_ready": "Use Bactopia plasmidfinder or mobsuite for project plasmid questions; ABRicate plasmidfinder is a bounded technical fallback.",
        "limitation": "Short-read assemblies can fragment plasmids; replicon hits do not reconstruct plasmid structure.",
    },
    {
        "question_id": "WGS_Q012",
        "route_area": "mobile_elements",
        "primary_route": "Bactopia ismapper or direct ISEScan",
        "bactopia_tools": ["ismapper"],
        "direct_tools": ["isescan"],
        "databases": [],
        "validation_applies": "",
        "recommendation_if_ready": "Use only after the project specifies insertion-sequence or mobile-element boundaries as an interpretable output.",
        "limitation": "Mobile-element boundaries can be uncertain on fragmented assemblies.",
    },
    {
        "question_id": "WGS_Q013",
        "route_area": "prophage",
        "primary_route": "Bactopia phispy or shared geNomAD database if selected",
        "bactopia_tools": ["phispy"],
        "direct_tools": [],
        "databases": ["genomad"],
        "validation_applies": "",
        "recommendation_if_ready": "Use Bactopia phispy first for isolate-WGS prophage screening; geNomAD can be selected when phage/plasmid classification is explicitly needed.",
        "limitation": "Prophage prediction requires manual review and does not prove active phage production.",
    },
    {
        "question_id": "WGS_Q014",
        "route_area": "defense_systems",
        "primary_route": "Bactopia defensefinder",
        "bactopia_tools": ["defensefinder"],
        "direct_tools": [],
        "databases": ["defensefinder_models"],
        "validation_applies": "defensefinder_models",
        "recommendation_if_ready": "Use Bactopia DefenseFinder when antiviral defense systems are the selected biological question and model provenance is reported.",
        "limitation": "Defense-system calls depend on model database version, gene-neighborhood context, and assembly quality.",
    },
    {
        "question_id": "WGS_Q015",
        "route_area": "crispr",
        "primary_route": "Direct MinCED for CRISPR arrays and spacer FASTA extraction",
        "bactopia_tools": [],
        "direct_tools": ["minced"],
        "databases": [],
        "validation_applies": "minced_crispr",
        "recommendation_if_ready": "Use direct MinCED for CRISPR array and spacer extraction when WGS_Q015 is selected; defer spacer target matching until a database is selected.",
        "limitation": "Short contigs can split CRISPR arrays; MinCED detects arrays/spacers but does not assign targets, Cas functionality, immunity, or phenotype.",
    },
    {
        "question_id": "WGS_Q021",
        "route_area": "pangenome",
        "primary_route": "Bactopia pangenome or direct Panaroo",
        "bactopia_tools": ["pangenome"],
        "direct_tools": ["panaroo"],
        "databases": [],
        "validation_applies": "",
        "recommendation_if_ready": "Use with same-species cohorts and consistent annotation only.",
        "limitation": "Pangenome results are sensitive to annotation consistency, paralog handling, and cohort composition.",
    },
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Directory for audit reports.")
    parser.add_argument("--no-write", action="store_true", help="Do not write reports.")
    parser.add_argument("--json", action="store_true", help="Print summary JSON.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_tsv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise SystemExit(f"Required TSV is missing: {path}")
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_tsv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def bactopia_tool_path(tool: str) -> Path:
    return BACTOPIA_TOOLS / tool


def tool_status(tool: str) -> tuple[str, str]:
    path = bactopia_tool_path(tool)
    main = path / "main.nf"
    schema = path / "nextflow_schema.json"
    if main.is_file() and schema.is_file():
        return "PRESENT", str(path)
    if main.is_file():
        return "PRESENT_SCHEMA_MISSING", str(path)
    return "MISSING", str(path)


def direct_tool_status(tool: str) -> tuple[str, str]:
    path = DIRECT_TOOLS.get(tool)
    if path and path.is_file():
        return "PRESENT", str(path)
    return "MISSING", str(path or "")


def database_status(database: str) -> tuple[str, str]:
    path = DATABASES.get(database)
    if path and path.exists():
        return "PRESENT", str(path)
    return "MISSING", str(path or "")


def load_validation(path: Path, report_name: str) -> dict[str, object]:
    if not path.is_file():
        return {"status": "NOT_RUN", "path": str(path)}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return {"status": "INVALID_JSON", "path": str(path)}
    data.setdefault("report_md", str((DEFAULT_OUTDIR / report_name).relative_to(ROOT)))
    return data


def route_readiness(target: dict[str, object], validations: dict[str, dict[str, object]]) -> tuple[str, str]:
    bactopia_tools = list(target["bactopia_tools"])
    direct_tools = list(target["direct_tools"])
    databases = list(target["databases"])

    missing_bactopia = [tool for tool in bactopia_tools if tool_status(tool)[0].startswith("MISSING")]
    present_bactopia = [tool for tool in bactopia_tools if tool_status(tool)[0].startswith("PRESENT")]
    present_direct = [tool for tool in direct_tools if direct_tool_status(tool)[0] == "PRESENT"]
    missing_databases = [database for database in databases if database_status(database)[0] == "MISSING"]
    validation_key = str(target.get("validation_applies", ""))
    validation = validations.get(validation_key, {"status": "NOT_RUN"})

    if validation_key == "abricate_legacy" and str(validation.get("status", "")).startswith("TECHNICAL_PASS"):
        if target.get("question_id") == "WGS_Q011":
            return "TECHNICAL_DIRECT_ABRICATE_PLASMID_SCREEN_PASS_LIMITED", "Existing ABRicate plasmidfinder validation output is present."
        return "TECHNICAL_DIRECT_ABRICATE_PASS_WITH_LIMITATIONS", "Existing ABRicate validation outputs are present."
    if validation_key == "defensefinder_models" and str(validation.get("status", "")).startswith("TECHNICAL_PASS"):
        return "TECHNICAL_BACTOPIA_DEFENSEFINDER_PASS_WITH_LIMITATIONS", "Existing Bactopia DefenseFinder validation output and model cache are present."
    if validation_key == "minced_crispr" and str(validation.get("status", "")).startswith("TECHNICAL_PASS"):
        return "TECHNICAL_DIRECT_MINCED_PASS_WITH_LIMITATIONS", "Existing direct MinCED validation outputs are present for array and spacer extraction."
    if missing_databases:
        return "NEEDS_DB_REVIEW", "Required database asset is missing or not registered for this route."
    if present_bactopia:
        return "READY_BACTOPIA_TOOL_NEEDS_VALIDATION", "Cached Bactopia tool workflow is present; run bounded validation before project interpretation."
    if present_direct:
        return "READY_DIRECT_TOOL_NEEDS_VALIDATION", "Direct local tool exists; use only with run-manifest provenance and bounded validation."
    if missing_bactopia and not direct_tools:
        return "NEEDS_ROUTE_REVIEW", "No default local route is ready for this question."
    return "NEEDS_ROUTE_REVIEW", "Route choice still needs project-specific review."


def build_rows() -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, dict[str, object]]]:
    matrix = {row["question_id"]: row for row in read_tsv(QUESTION_MATRIX)}
    registry = read_tsv(REGISTRY)
    registry_status = {row["asset_id"]: row.get("status", "") for row in registry}
    validations = {
        "abricate_legacy": load_validation(ABRICATE_VALIDATION_JSON, "accessory_abricate_legacy_validation.md"),
        "defensefinder_models": load_validation(DEFENSEFINDER_VALIDATION_JSON, "accessory_defensefinder_validation.md"),
        "minced_crispr": load_validation(CRISPR_MINCED_VALIDATION_JSON, "accessory_crispr_minced_validation.md"),
    }
    rows: list[dict[str, object]] = []
    db_rows: list[dict[str, object]] = []

    for target in TARGETS:
        question_id = str(target["question_id"])
        question = matrix.get(question_id, {})
        bactopia_statuses = [f"{tool}:{tool_status(tool)[0]}" for tool in target["bactopia_tools"]]
        bactopia_paths = [tool_status(tool)[1] for tool in target["bactopia_tools"]]
        direct_statuses = [f"{tool}:{direct_tool_status(tool)[0]}" for tool in target["direct_tools"]]
        direct_paths = [direct_tool_status(tool)[1] for tool in target["direct_tools"]]
        database_statuses = [f"{database}:{database_status(database)[0]}" for database in target["databases"]]
        database_paths = [database_status(database)[1] for database in target["databases"]]
        readiness, reason = route_readiness(target, validations)
        validation_key = str(target.get("validation_applies", ""))
        validation = validations.get(validation_key, {"status": "NOT_RUN"})
        rows.append(
            {
                "question_id": question_id,
                "question_family": question.get("question_family", ""),
                "route_area": target["route_area"],
                "biological_question": question.get("biological_question", ""),
                "current_matrix_status": question.get("readiness_status", ""),
                "accessory_readiness_status": readiness,
                "readiness_reason": reason,
                "primary_route": target["primary_route"],
                "bactopia_tools": ";".join(bactopia_statuses),
                "bactopia_tool_paths": ";".join(bactopia_paths),
                "direct_tools": ";".join(direct_statuses),
                "direct_tool_paths": ";".join(direct_paths),
                "database_assets": ";".join(database_statuses),
                "database_paths": ";".join(database_paths),
                "validation_status": validation.get("status", "NOT_RUN") if validation_key else "NOT_RUN_FOR_ROUTE",
                "recommendation": target["recommendation_if_ready"],
                "limitation": target["limitation"],
                "next_action": next_action(readiness, question_id),
            }
        )

    for database_id, path in DATABASES.items():
        registry_id = REGISTRY_ALIASES.get(database_id, database_id)
        db_rows.append(
            {
                "database_id": database_id,
                "path": str(path),
                "exists": str(path.exists()),
                "registry_status": registry_status.get(registry_id, "NOT_LISTED_EXACTLY"),
                "reuse_decision": database_reuse_decision(database_id, path.exists()),
            }
        )

    return rows, db_rows, validations


def next_action(readiness: str, question_id: str) -> str:
    if readiness.startswith("TECHNICAL_BACTOPIA_DEFENSEFINDER"):
        return "Use Bactopia DefenseFinder with model/version limitations when the project asks for antiviral defense systems."
    if readiness.startswith("TECHNICAL_DIRECT_MINCED"):
        return "Use direct MinCED for CRISPR array and spacer extraction; do not infer spacer targets or CRISPR-Cas function without a selected database and interpretation plan."
    if readiness.startswith("TECHNICAL_DIRECT_ABRICATE"):
        return "Use for bounded ABRicate screening with explicit database/threshold limitations; prefer Bactopia route when it is validated."
    if readiness == "READY_BACTOPIA_TOOL_NEEDS_VALIDATION":
        return "Run a bounded validation on existing Bactopia test outputs before real project use."
    if readiness == "READY_DIRECT_TOOL_NEEDS_VALIDATION":
        return "Create a small validation command and run-manifest entry before real project use."
    if readiness == "NEEDS_DB_REVIEW":
        return "Register exact database version, path, source, reuse terms, and disk impact before running."
    if question_id == "WGS_Q015":
        return "Run or inspect the bounded MinCED validation before using CRISPR array/spacer output."
    return "Review route choice from the biological question before adding tools."


def database_reuse_decision(database_id: str, exists: bool) -> str:
    if not exists:
        return "MISSING_OR_NOT_REGISTERED"
    if database_id == "abricate_legacy":
        return "REUSABLE_WITH_LIMITATIONS_AS_STORAGE_SYMLINK_TO_EXISTING_ENV_DB"
    if database_id == "defensefinder_models":
        return "READY_AFTER_BACTOPIA_VALIDATION_WITH_MODEL_TAR_IN_SHARED_DB"
    if database_id == "genomad":
        return "SHARED_DB_AVAILABLE_NEEDS_WGS_ROUTE_VALIDATION"
    return "REGISTERED_SHARED_DB_AVAILABLE_WHEN_ROUTE_SELECTED"


def write_markdown(path: Path, rows: list[dict[str, object]], db_rows: list[dict[str, object]], validations: dict[str, dict[str, object]]) -> None:
    counts = Counter(str(row["accessory_readiness_status"]) for row in rows)
    lines = [
        "# WGS Accessory Route Readiness",
        "",
        "Status: `PASS_WITH_LIMITATIONS`",
        f"Checked UTC: `{now_utc()}`",
        "",
        "This is a route-readiness audit, not biological validation. It is intended to prevent future agents from reinstalling tools or downloading databases before checking what already exists.",
        "",
        "## Status Counts",
        "",
    ]
    for status, count in sorted(counts.items()):
        lines.append(f"- `{status}`: `{count}`")
    lines.extend(
        [
            "",
            "## Validation Evidence",
            "",
            f"- ABRicate status: `{validations['abricate_legacy'].get('status', 'NOT_RUN')}`",
            f"- ABRicate report: `{validations['abricate_legacy'].get('report_md', '')}`",
            f"- DefenseFinder status: `{validations['defensefinder_models'].get('status', 'NOT_RUN')}`",
            f"- DefenseFinder report: `{validations['defensefinder_models'].get('report_md', '')}`",
            f"- CRISPR MinCED status: `{validations['minced_crispr'].get('status', 'NOT_RUN')}`",
            f"- CRISPR MinCED report: `{validations['minced_crispr'].get('report_md', '')}`",
            "",
            "## Route Recommendations",
            "",
            "| Question | Route area | Readiness | Recommendation |",
            "| --- | --- | --- | --- |",
        ]
    )
    for row in rows:
        lines.append(
            f"| `{row['question_id']}` | `{row['route_area']}` | `{row['accessory_readiness_status']}` | {row['recommendation']} |"
        )
    lines.extend(["", "## Database Decisions", "", "| Database | Exists | Decision |", "| --- | --- | --- |"])
    for row in db_rows:
        lines.append(f"| `{row['database_id']}` | `{row['exists']}` | {row['reuse_decision']} |")
    lines.extend(
        [
            "",
            "## Practical Next Step",
            "",
            "Use validated ABRicate, DefenseFinder, and MinCED only when a project selects those questions. For richer plasmid, prophage, mobile-element, CRISPR spacer-target, or pangenome analyses, validate the corresponding route and database before real project use.",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def write_reports(outdir: Path, rows: list[dict[str, object]], db_rows: list[dict[str, object]], validations: dict[str, dict[str, object]]) -> dict[str, object]:
    outdir.mkdir(parents=True, exist_ok=True)
    route_tsv = outdir / "accessory_route_readiness.tsv"
    db_tsv = outdir / "accessory_route_database_decisions.tsv"
    md_path = outdir / "accessory_route_readiness.md"
    json_path = outdir / "accessory_route_readiness.json"
    write_tsv(
        route_tsv,
        [
            "question_id",
            "question_family",
            "route_area",
            "biological_question",
            "current_matrix_status",
            "accessory_readiness_status",
            "readiness_reason",
            "primary_route",
            "bactopia_tools",
            "bactopia_tool_paths",
            "direct_tools",
            "direct_tool_paths",
            "database_assets",
            "database_paths",
            "validation_status",
            "recommendation",
            "limitation",
            "next_action",
        ],
        rows,
    )
    write_tsv(db_tsv, ["database_id", "path", "exists", "registry_status", "reuse_decision"], db_rows)
    write_markdown(md_path, rows, db_rows, validations)
    summary = {
        "status": "PASS_WITH_LIMITATIONS",
        "checked_utc": now_utc(),
        "route_count": len(rows),
        "database_count": len(db_rows),
        "status_counts": dict(sorted(Counter(str(row["accessory_readiness_status"]) for row in rows).items())),
        "abricate_validation_status": validations["abricate_legacy"].get("status", "NOT_RUN"),
        "defensefinder_validation_status": validations["defensefinder_models"].get("status", "NOT_RUN"),
        "crispr_minced_validation_status": validations["minced_crispr"].get("status", "NOT_RUN"),
        "reports": {
            "route_tsv": str(route_tsv.relative_to(ROOT)),
            "database_tsv": str(db_tsv.relative_to(ROOT)),
            "markdown": str(md_path.relative_to(ROOT)),
            "json": str(json_path.relative_to(ROOT)),
        },
    }
    json_path.write_text(json.dumps({"summary": summary, "routes": rows, "databases": db_rows, "validations": validations}, indent=2, sort_keys=True) + "\n")
    return summary


def main() -> int:
    args = parse_args()
    rows, db_rows, validations = build_rows()
    summary = {
        "status": "PASS_WITH_LIMITATIONS",
        "checked_utc": now_utc(),
        "route_count": len(rows),
        "database_count": len(db_rows),
        "status_counts": dict(sorted(Counter(str(row["accessory_readiness_status"]) for row in rows).items())),
        "abricate_validation_status": validations["abricate_legacy"].get("status", "NOT_RUN"),
        "defensefinder_validation_status": validations["defensefinder_models"].get("status", "NOT_RUN"),
        "crispr_minced_validation_status": validations["minced_crispr"].get("status", "NOT_RUN"),
    }
    if not args.no_write:
        summary = write_reports(args.outdir, rows, db_rows, validations)
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"STATUS\t{summary['status']}")
        print(f"ROUTES\t{summary['route_count']}")
        print(f"ABRICATE_VALIDATION\t{summary['abricate_validation_status']}")
        print(f"DEFENSEFINDER_VALIDATION\t{summary['defensefinder_validation_status']}")
        print(f"CRISPR_MINCED_VALIDATION\t{summary['crispr_minced_validation_status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

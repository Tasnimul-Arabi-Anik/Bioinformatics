#!/usr/bin/env python3
"""Audit nf-core route, tool, workflow-cache, and validation readiness."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTDIR = ROOT / "08_reports" / "workspace_consolidation"
VALIDATION_DIR = ROOT / "08_reports" / "validation"
WORKFLOW_ASSETS = ROOT / "04_workflows" / "nextflow_home" / "assets" / "nf-core"
LOCAL_NF_CORE_REL = Path("04_workflows") / "nfcore_cli_env" / "bin" / "nf-core"
LOCAL_SHELLCHECK_REL = Path("04_workflows") / "static_lint_env" / "bin" / "shellcheck"
PIPELINE_VERSION_ENV = ROOT / "05_configs" / "pipeline_versions.env"
ROUTES = {
    "taxprofiler": {
        "wrapper": "09_scripts/run_taxprofiler.sh",
        "env_key": "TAXPROFILER_VERSION",
        "primary_version": "2.0.0",
        "biological_reports": [
            "08_reports/mock_validation/zymo_d6306_taxprofiler_pluspf16_summary.md",
            "08_reports/mock_validation/zymo_d6306_taxprofiler_positive_control_summary.md",
            "08_reports/publication_reproduction/bmicrobiome_brain_health_2026/interpretation.md",
        ],
        "database_note": "PlusPF-16 and Zymo positive-control Kraken2 databases have verified /mnt/storage/db copies; real-project database selection still needs blueprint justification.",
        "docker_keywords": ["kraken2", "bracken", "fastp", "multiqc"],
    },
    "mag": {
        "wrapper": "09_scripts/run_mag.sh",
        "env_key": "MAG_VERSION",
        "primary_version": "5.4.2",
        "biological_reports": [
            "08_reports/mag_biological_validation/mag_route_readiness_synthesis.md",
            "08_reports/mag_biological_validation/mbarc26_mock_community_alignment_truth_scoring.md",
            "08_reports/mag_biological_validation/cami1_low_complexity_read_truth_summary.md",
            "08_reports/mag_biological_validation/cami2_toy_mouse_gut_amber_style_summary.md",
        ],
        "database_note": "MAG assembly/binning route is runnable; GTDB-Tk R232, CheckM2 v1.1.0, broad BUSCO ODB12 lineages, and linked CheckM1 are staged or linked but remain project-selection gated; CAT and extra MAG resources remain deferred until the biological question requires them.",
        "docker_keywords": ["megahit", "metabat2", "maxbin2", "spades", "busco", "prokka", "quast", "bowtie2", "semibin", "ale"],
    },
    "ampliseq": {
        "wrapper": "09_scripts/run_ampliseq.sh",
        "env_key": "AMPLISEQ_VERSION",
        "primary_version": "2.17.0",
        "biological_reports": [
            "08_reports/paper_reproduction/dada2_mock12_summary.md",
            "08_reports/paper_reproduction/gohl_mock20_summary.md",
            "08_reports/publication_reproduction/ten_publication_readiness_summary.md",
            "08_reports/real_manuscript_reproduction/bmc_abx_cbm_colitis_2024/comparison_summary.md",
        ],
        "database_note": "Amplicon route is technically and biologically exercised, but primer and reference-database choices remain marker/project-specific.",
        "docker_keywords": ["dada2", "cutadapt", "qiime2", "phyloseq", "barrnap", "biostrings", "treesummarizedexperiment"],
    },
    "funcscan": {
        "wrapper": "09_scripts/run_funcscan.sh",
        "env_key": "FUNCSCAN_VERSION",
        "primary_version": "3.0.0",
        "biological_reports": [
            "08_reports/publication_reproduction/lancet_mcr1_phnshp45_2016/funcscan_output_assertion.json",
            "08_reports/publication_reproduction/lancet_mcr1_phnshp45_2016/interpretation.md",
        ],
        "database_note": "AMRFinderPlus 2025-07-16.1 is verified under /mnt/storage/db; CARD/RGI, DeepARG, antiSMASH and other functional databases are deferred unless the project question requires them.",
        "docker_keywords": ["amrfinder", "abricate", "fargene", "rgi", "deeparg", "ampcombi", "macrel", "hamronization"],
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit route readiness without launching pipelines or downloading data.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Workspace root.")
    parser.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR, help="Report output directory.")
    parser.add_argument("--json", action="store_true", help="Print summary JSON to stdout.")
    parser.add_argument("--no-write", action="store_true", help="Run checks without writing report files.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def relpath(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def run_command(command: list[str]) -> tuple[int, str, str]:
    try:
        result = subprocess.run(command, text=True, capture_output=True, check=False)
    except OSError as exc:
        return 127, "", str(exc)
    return result.returncode, result.stdout, result.stderr


def parse_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("'\"")
    return values


def resolve_command(command: str, root: Path) -> str:
    path = shutil.which(command)
    if path:
        return path
    if command == "nf-core":
        local = root / LOCAL_NF_CORE_REL
        if local.exists() and local.is_file():
            return str(local)
    if command == "shellcheck":
        local = root / LOCAL_SHELLCHECK_REL
        if local.exists() and local.is_file():
            return str(local)
    return ""


def command_records(root: Path) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    version_args = {
        "java": ["-version"],
        "nextflow": ["-version"],
        "docker": ["--version"],
        "mamba": ["--version"],
        "conda": ["--version"],
        "nf-core": ["--version"],
        "nucmer": ["--version"],
        "delta-filter": ["-h"],
        "show-coords": ["-h"],
        "shellcheck": ["--version"],
    }
    for command in ["java", "nextflow", "docker", "mamba", "conda", "nf-core", "shellcheck", "nucmer", "delta-filter", "show-coords"]:
        path = resolve_command(command, root)
        version = ""
        status = "FOUND" if path else "MISSING"
        if path:
            _, stdout, stderr = run_command([path] + version_args[command])
            version_lines = [line.strip() for line in (stdout or stderr).splitlines() if line.strip()]
            if command == "nf-core":
                version_matches = [line for line in version_lines if "nf-core" in line.lower() and "version" in line.lower()]
                version = version_matches[-1] if version_matches else (version_lines[-1] if version_lines else "")
            elif command == "shellcheck":
                version_matches = [line for line in version_lines if line.lower().startswith("version:")]
                version = version_matches[0] if version_matches else (version_lines[0] if version_lines else "")
            elif command == "nextflow":
                version_matches = [line for line in version_lines if line.lower().startswith("version ")]
                version = version_matches[0] if version_matches else (version_lines[0] if version_lines else "")
            else:
                version = version_lines[0] if version_lines else ""
        records.append({"command": command, "status": status, "path": path, "version": version})
    return records

def docker_images() -> tuple[list[dict[str, object]], list[str]]:
    if not shutil.which("docker"):
        return [], ["docker not found on PATH"]
    code, stdout, stderr = run_command(["docker", "image", "ls", "--format", "{{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.Size}}"])
    if code != 0:
        return [], [stderr.strip() or "docker image ls failed"]
    images: list[dict[str, object]] = []
    for line in stdout.splitlines():
        parts = line.split("\t")
        if len(parts) != 4:
            continue
        repository, tag, image_id, size = parts
        route_matches = [
            route
            for route, cfg in ROUTES.items()
            if any(keyword in f"{repository}:{tag}".lower() for keyword in cfg["docker_keywords"])
        ]
        image_class = "route_related" if route_matches else "external_or_unrelated"
        if repository.startswith("fetchm") or repository.startswith("fetchm_webapp"):
            image_class = "unrelated_fetchm_project"
        images.append(
            {
                "repository": repository,
                "tag": tag,
                "image_id": image_id,
                "size": size,
                "route_matches": ",".join(route_matches),
                "image_class": image_class,
            }
        )
    return sorted(images, key=lambda row: (str(row["image_class"]), str(row["repository"]), str(row["tag"]))), []


def wrapper_record(root: Path, route: str, wrapper: Path) -> dict[str, object]:
    path = root / wrapper
    exists = path.exists()
    text = path.read_text(errors="ignore") if exists else ""
    return {
        "route": route,
        "wrapper": str(wrapper),
        "exists": exists,
        "has_set_euo_pipefail": "set -euo pipefail" in text,
        "uses_nextflow": "nextflow" in text and "run nf-core/" in text,
        "uses_resume": "-resume" in text,
        "uses_disk_gate": "MAX_WORKSPACE_GB" in text and "du -s" in text,
        "uses_local_config": "05_configs/local_" in text,
        "records_logs": "10_logs" in text and "tee" in text,
    }


def load_validation_reports(root: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for path in sorted((root / "08_reports" / "validation").glob("*.json")):
        try:
            payload = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, dict) or "pipeline" not in payload:
            continue
        rows.append(
            {
                "report": str(path),
                "pipeline": payload.get("pipeline", ""),
                "version": payload.get("version", ""),
                "status": payload.get("status", ""),
                "output_assertion": payload.get("output_assertion", ""),
                "result_directory": payload.get("result_directory", ""),
                "biological_output_count": len(payload.get("biological_outputs") or []),
                "pipeline_info_count": len(payload.get("pipeline_info_files") or []),
                "issue_count": len(payload.get("issues") or []),
                "resume_evidence": bool(payload.get("logs")) and any("resume" in str(item) for item in payload.get("logs", [])),
            }
        )
    return rows


def best_validation(route: str, reports: list[dict[str, object]]) -> dict[str, object] | None:
    candidates = [row for row in reports if row["pipeline"] == route]
    passing = [row for row in candidates if row["status"] == "PASS" and row["output_assertion"] == "PASS"]
    if passing:
        return sorted(passing, key=lambda row: str(row["report"]))[-1]
    if candidates:
        return sorted(candidates, key=lambda row: str(row["report"]))[-1]
    return None


def primary_validation(route: str, version: str, reports: list[dict[str, object]]) -> dict[str, object] | None:
    candidates = [row for row in reports if row["pipeline"] == route and row["version"] == version]
    if candidates:
        return sorted(candidates, key=lambda row: str(row["report"]))[-1]
    return None


def validation_mode(report: dict[str, object] | None) -> str:
    if not report:
        return ""
    stem = Path(str(report["report"])).stem
    return "compatibility" if stem.endswith("-compat") else "primary"


def validation_basis(
    pinned_version: str,
    primary: dict[str, object] | None,
    best: dict[str, object] | None,
    primary_pass: bool,
    best_pass: bool,
) -> tuple[str, str, str]:
    primary_mode = validation_mode(primary)
    if primary_pass:
        if primary_mode == "compatibility":
            return (
                "PRIMARY_VERSION_PASS_FROM_COMPATIBILITY_RECORD",
                "Operational pin is backed by a compatibility validation record; see docs/technical_validation_blockers.md for the original blocker and promotion context.",
                "Use route-specific project and biological gates before interpretation; do not install extra tools or databases by default.",
            )
        return (
            "PRIMARY_VALIDATION_PASS",
            "Primary technical validation passed; biological interpretation still depends on route reports and database decisions.",
            "Use route-specific project and biological gates before interpretation; no new tool install is implied.",
        )
    if best_pass and best:
        if str(best["version"]) == pinned_version:
            return (
                "PINNED_VERSION_COMPATIBILITY_PASS",
                "Official primary technical validation did not fully pass, but a bounded compatibility run passed for the same pinned release. This proves technical execution only, not biological accuracy.",
                "Keep PASS_WITH_LIMITATIONS; rerun primary validation only after the documented blocker is resolved, and do not install databases solely to silence this warning.",
            )
        return (
            "ALTERNATE_VERSION_COMPATIBILITY_PASS",
            "The operational pin lacks a primary PASS and readiness relies on a different passing compatibility version. This proves technical execution only, not biological accuracy.",
            "Keep PASS_WITH_LIMITATIONS or FAIL until the operational pin is revalidated; do not launch broad analyses without route-specific review.",
        )
    return (
        "NO_PASSING_TECHNICAL_VALIDATION",
        "No passing technical validation report was found for this route.",
        "Resolve technical validation before using this route for project or biological claims.",
    )


def biological_reports(root: Path, paths: list[str]) -> tuple[int, str]:
    existing: list[str] = []
    for item in paths:
        path = root / item
        if path.exists():
            existing.append(item)
    return len(existing), ";".join(existing)


def route_records(root: Path, env: dict[str, str], validation_reports: list[dict[str, object]], images: list[dict[str, object]]) -> tuple[list[dict[str, object]], list[dict[str, str]]]:
    rows: list[dict[str, object]] = []
    issues: list[dict[str, str]] = []
    for route, cfg in ROUTES.items():
        wrapper = wrapper_record(root, route, Path(str(cfg["wrapper"])))
        pinned_version = env.get(str(cfg["env_key"]), str(cfg["primary_version"]))
        primary = primary_validation(route, pinned_version, validation_reports)
        best = best_validation(route, validation_reports)
        workflow_cache = root / WORKFLOW_ASSETS.relative_to(ROOT) / route
        biological_count, biological_list = biological_reports(root, list(cfg["biological_reports"]))
        docker_count = sum(1 for image in images if route in str(image.get("route_matches", "")).split(","))
        wrapper_ok = all(
            bool(wrapper[key])
            for key in [
                "exists",
                "has_set_euo_pipefail",
                "uses_nextflow",
                "uses_resume",
                "uses_disk_gate",
                "uses_local_config",
                "records_logs",
            ]
        )
        best_pass = bool(best and best["status"] == "PASS" and best["output_assertion"] == "PASS")
        primary_pass = bool(primary and primary["status"] == "PASS" and primary["output_assertion"] == "PASS")
        route_basis, route_caveat, next_validation_action = validation_basis(
            pinned_version, primary, best, primary_pass, best_pass
        )
        workflow_cached = workflow_cache.exists()
        if not wrapper_ok:
            issues.append({"severity": "ERROR", "route": route, "code": "wrapper_not_ready", "message": "wrapper missing required safety/run features"})
        if not best_pass:
            issues.append({"severity": "ERROR", "route": route, "code": "no_passing_technical_validation", "message": "no PASS technical validation report found"})
        if not workflow_cached:
            issues.append({"severity": "WARN", "route": route, "code": "workflow_cache_missing", "message": f"nf-core workflow asset is not cached: {workflow_cache}"})
        if best_pass and not primary_pass:
            issues.append(
                {
                    "severity": "WARN",
                    "route": route,
                    "code": "compatibility_validation_used",
                    "message": f"official primary validation for pinned {pinned_version} did not PASS; bounded compatibility PASS is {best['version']} from {best['report']}",
                }
            )
        if biological_count == 0:
            issues.append({"severity": "WARN", "route": route, "code": "no_biological_reports", "message": "no route biological evidence reports found"})
        rows.append(
            {
                "route": route,
                "pinned_version": pinned_version,
                "wrapper": wrapper["wrapper"],
                "wrapper_ready": wrapper_ok,
                "workflow_cached": workflow_cached,
                "docker_route_image_count": docker_count,
                "primary_validation_status": primary["status"] if primary else "",
                "primary_validation_output_assertion": primary["output_assertion"] if primary else "",
                "primary_validation_report": relpath(Path(str(primary["report"])), root) if primary else "",
                "primary_validation_mode": validation_mode(primary),
                "best_validation_status": best["status"] if best else "",
                "best_validation_version": best["version"] if best else "",
                "best_validation_report": relpath(Path(str(best["report"])), root) if best else "",
                "best_validation_mode": validation_mode(best),
                "best_validation_resume_evidence": best["resume_evidence"] if best else False,
                "validation_basis": route_basis,
                "technical_caveat": route_caveat,
                "next_validation_action": next_validation_action,
                "biological_report_count": biological_count,
                "biological_reports": biological_list,
                "database_note": cfg["database_note"],
                "route_status": "PASS_WITH_LIMITATIONS" if best_pass and wrapper_ok else "FAIL",
            }
        )
    return rows, issues


def cleanup_candidates(images: list[dict[str, object]]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for image in images:
        if image["image_class"] == "unrelated_fetchm_project":
            rows.append(
                {
                    "candidate_id": f"docker_image:{image['repository']}:{image['tag']}",
                    "candidate_type": "unrelated_docker_image",
                    "path": f"{image['repository']}:{image['tag']}",
                    "size": image["size"],
                    "recommended_action": "review with FetchM/webapp owner before any Docker cleanup; do not prune globally",
                    "requires_approval": True,
                    "risk": "image appears unrelated to this metagenome workspace but may be needed by another project",
                }
            )
    return rows


def write_tsv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        path.write_text("")
        return
    fields = list(rows[0].keys())
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(path: Path, result: dict[str, object]) -> None:
    summary = result["summary"]
    lines = [
        "# Pipeline and Tool Readiness Audit",
        "",
        f"Status: `{summary['status']}`",
        "",
        f"Generated: `{summary['timestamp_utc']}`",
        "",
        "## Summary",
        "",
        f"- Routes audited: `{summary['route_count']}`",
        f"- Route statuses: `{summary['route_status_counts']}`",
        f"- Core command errors: `{summary['command_error_count']}`",
        f"- Route/tool errors: `{summary['error_count']}`",
        f"- Warnings: `{summary['warning_count']}`",
        f"- Docker image tags inventoried: `{summary['docker_image_count']}`",
        f"- Unique Docker image IDs: `{summary['docker_unique_image_count']}`",
        f"- Docker cleanup review candidates: `{summary['cleanup_candidate_count']}` tags / `{summary['cleanup_candidate_unique_image_count']}` unique image IDs",
        "",
        "## Command Inventory",
        "",
        "| Command | Status | Path | Version |",
        "| --- | --- | --- | --- |",
    ]
    for row in result["commands"]:
        lines.append(
            f"| `{row['command']}` | `{row['status']}` | `{row['path']}` | {row['version']} |"
        )
    lines.extend([
        "",
        "Workspace-local support tools are intentionally lightweight. The `nf-core` CLI is for pipeline inspection and launch-file review; ShellCheck is for Bash linting. Pipeline execution remains through the wrappers, Nextflow, Docker, and the pinned route versions.",
        "",
        "## Route Readiness",
        "",
    ])
    for row in result["routes"]:
        lines.extend(
            [
                f"### {row['route']}",
                "",
                f"- Status: `{row['route_status']}`",
                f"- Pinned version: `{row['pinned_version']}`",
                f"- Wrapper ready: `{row['wrapper_ready']}`",
                f"- Workflow cached: `{row['workflow_cached']}`",
                f"- Route-related Docker images: `{row['docker_route_image_count']}`",
                f"- Primary validation: `{row['primary_validation_status']}` / `{row['primary_validation_output_assertion']}`",
                f"- Primary validation mode: `{row['primary_validation_mode']}`",
                f"- Best technical validation: `{row['best_validation_status']}` `{row['best_validation_version']}` from `{row['best_validation_report']}`",
                f"- Best technical validation mode: `{row['best_validation_mode']}`",
                f"- Resume evidence: `{row['best_validation_resume_evidence']}`",
                f"- Validation basis: `{row['validation_basis']}`",
                f"- Technical caveat: {row['technical_caveat']}",
                f"- Next validation action: {row['next_validation_action']}",
                f"- Biological evidence reports: `{row['biological_report_count']}`",
                f"- Database note: {row['database_note']}",
                "",
            ]
        )
    lines.extend(["## Issues", ""])
    if result["issues"]:
        for issue in result["issues"]:
            lines.append(f"- `{issue['severity']}` `{issue['code']}` `{issue.get('route', '')}`: {issue['message']}")
    else:
        lines.append("No issues found.")
    lines.extend(["", "## Cleanup Position", ""])
    lines.append("Docker cleanup candidates are review items only. Docker tags can share layers and image IDs, so do not sum tag sizes as recoverable disk. Do not remove images or run global Docker prune without explicit approval and unrelated-project review.")
    lines.extend(
        [
            "",
            "## Report Files",
            "",
            f"- JSON: `{result['outputs']['json']}`",
            f"- Routes TSV: `{result['outputs']['routes']}`",
            f"- Commands TSV: `{result['outputs']['commands']}`",
            f"- Docker images TSV: `{result['outputs']['docker_images']}`",
            f"- Cleanup candidates TSV: `{result['outputs']['cleanup_candidates']}`",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    outdir = args.outdir if args.outdir.is_absolute() else root / args.outdir
    env = parse_env(root / PIPELINE_VERSION_ENV.relative_to(ROOT))
    commands = command_records(root)
    command_issues: list[dict[str, str]] = []
    for row in commands:
        if row["command"] in {"java", "nextflow", "docker"} and row["status"] != "FOUND":
            command_issues.append({"severity": "ERROR", "route": "runtime", "code": "missing_core_command", "message": f"{row['command']} not found"})
        elif row["command"] == "nf-core" and row["status"] != "FOUND":
            command_issues.append({"severity": "WARN", "route": "runtime", "code": "nf_core_cli_missing", "message": "nf-core CLI not found; wrappers can still run through Nextflow/Docker"})
    images, docker_errors = docker_images()
    for message in docker_errors:
        command_issues.append({"severity": "ERROR", "route": "runtime", "code": "docker_inventory_failed", "message": message})
    validation_reports = load_validation_reports(root)
    routes, route_issues = route_records(root, env, validation_reports, images)
    issues = command_issues + route_issues
    candidates = cleanup_candidates(images)
    errors = sum(1 for issue in issues if issue["severity"] == "ERROR")
    warnings = sum(1 for issue in issues if issue["severity"] == "WARN")
    route_status_counts: dict[str, int] = {}
    for row in routes:
        route_status_counts[str(row["route_status"])] = route_status_counts.get(str(row["route_status"]), 0) + 1
    status = "FAIL" if errors else "PASS_WITH_LIMITATIONS" if warnings else "PASS"
    cleanup_unique_ids = {
        str(image["image_id"])
        for image in images
        if any(candidate["path"] == f"{image['repository']}:{image['tag']}" for candidate in candidates)
    }
    outputs = {
        "json": str(outdir / "pipeline_tool_readiness_audit.json"),
        "markdown": str(outdir / "pipeline_tool_readiness_audit.md"),
        "routes": str(outdir / "pipeline_tool_readiness_routes.tsv"),
        "commands": str(outdir / "pipeline_tool_readiness_commands.tsv"),
        "docker_images": str(outdir / "pipeline_tool_readiness_docker_images.tsv"),
        "cleanup_candidates": str(outdir / "pipeline_tool_readiness_cleanup_candidates.tsv"),
    }
    summary = {
        "status": status,
        "timestamp_utc": now_utc(),
        "route_count": len(routes),
        "route_status_counts": route_status_counts,
        "command_error_count": sum(1 for issue in command_issues if issue["severity"] == "ERROR"),
        "error_count": errors,
        "warning_count": warnings,
        "validation_report_count": len(validation_reports),
        "docker_image_count": len(images),
        "docker_unique_image_count": len({str(image["image_id"]) for image in images}),
        "cleanup_candidate_count": len(candidates),
        "cleanup_candidate_unique_image_count": len(cleanup_unique_ids),
    }
    result = {
        "summary": summary,
        "issues": issues,
        "routes": routes,
        "commands": commands,
        "docker_images": images,
        "cleanup_candidates": candidates,
        "outputs": outputs,
    }
    if not args.no_write:
        outdir.mkdir(parents=True, exist_ok=True)
        Path(outputs["json"]).write_text(json.dumps(result, indent=2) + "\n")
        write_markdown(Path(outputs["markdown"]), result)
        write_tsv(Path(outputs["routes"]), routes)
        write_tsv(Path(outputs["commands"]), commands)
        write_tsv(Path(outputs["docker_images"]), images)
        write_tsv(Path(outputs["cleanup_candidates"]), candidates)
    if args.json:
        print(json.dumps({"summary": summary, "issues": issues}, indent=2))
    else:
        print(f"Status: {status}")
        print(f"Errors: {errors}")
        print(f"Warnings: {warnings}")
        if not args.no_write:
            print(f"Report: {outputs['markdown']}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

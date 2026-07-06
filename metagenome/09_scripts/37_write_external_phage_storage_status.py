#!/usr/bin/env python3
"""Write the concise external phage storage status report from current audits."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REVIEW = ROOT / "01_metadata" / "_shared_databases" / "unregistered_storage_asset_review.tsv"
DEFAULT_UNREGISTERED_ASSETS = ROOT / "08_reports" / "workspace_consolidation" / "shared_database_unregistered_storage_assets.tsv"
DEFAULT_IPHOP_AUDIT = ROOT / "08_reports" / "workspace_consolidation" / "iphop_staging_audit.json"
DEFAULT_OUTPUT = ROOT / "08_reports" / "workspace_consolidation" / "external_phage_storage_asset_status_20260704.md"
DEFAULT_JSON_OUTPUT = ROOT / "08_reports" / "workspace_consolidation" / "external_phage_storage_asset_status_20260704.json"
PHAGE_ASSET_ORDER = ("checkv", "genomad", "iphop", "phabox", "pharokka", "phold")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Regenerate the concise external phage storage status report from the "
            "unregistered-storage review queue and current non-destructive audits."
        )
    )
    parser.add_argument("--review", type=Path, default=DEFAULT_REVIEW, help="Unregistered storage review TSV.")
    parser.add_argument(
        "--unregistered-assets",
        type=Path,
        default=DEFAULT_UNREGISTERED_ASSETS,
        help="Generated unregistered storage asset TSV from 28_audit_shared_databases.py.",
    )
    parser.add_argument("--iphop-audit", type=Path, default=DEFAULT_IPHOP_AUDIT, help="iPHoP staging audit JSON.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Markdown status report to write.")
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON_OUTPUT, help="Machine-readable summary JSON to write.")
    parser.add_argument("--json", action="store_true", help="Print a machine-readable summary to stdout.")
    parser.add_argument("--no-write", action="store_true", help="Validate inputs and render in memory without writing.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_tsv(path: Path, required_columns: set[str]) -> list[dict[str, str]]:
    if not path.is_file():
        raise SystemExit(f"ERROR: missing required TSV: {path}")
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        missing = sorted(required_columns - set(reader.fieldnames or []))
        if missing:
            raise SystemExit(f"ERROR: {path} missing required columns: {', '.join(missing)}")
        return [dict(row) for row in reader]


def read_iphop_audit(path: Path) -> dict[str, object]:
    if not path.is_file():
        raise SystemExit(f"ERROR: missing required iPHoP audit JSON: {path}")
    try:
        payload = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise SystemExit(f"ERROR: invalid JSON in {path}: {exc}") from exc
    summary = payload.get("summary")
    if not isinstance(summary, dict):
        raise SystemExit(f"ERROR: {path} does not contain a summary object")
    return summary


def by_asset(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    return {row.get("asset_name", "").strip(): row for row in rows if row.get("asset_name", "").strip()}


def bool_text(value: object) -> str:
    return "True" if bool(value) else "False"


def render_report(
    review_rows: list[dict[str, str]],
    asset_rows: list[dict[str, str]],
    iphop_summary: dict[str, object],
    timestamp: str,
) -> str:
    review_by_name = by_asset(review_rows)
    assets_by_name = by_asset(asset_rows)
    missing = [name for name in PHAGE_ASSET_ORDER if name not in review_by_name]
    if missing:
        raise SystemExit("ERROR: missing phage asset review rows: " + ", ".join(missing))

    lines = [
        "# External Phage Storage Asset Status - 2026-07-04",
        "",
        "## Decision",
        "",
        (
            "The phage-related roots under `/mnt/storage/db` are known external assets, not "
            "metagenome-workspace databases. Do not delete, move, promote, or use them for workspace "
            "analysis unless a project blueprint or validation plan explicitly selects a viral/phage route "
            "and records source, version, checksum, reuse terms, biological reason, interpreted output, "
            "and limitations."
        ),
        "",
        "This report exists to prevent duplicate downloads and accidental promotion while another PhageFlow-oriented session may own these resources.",
        "",
        f"Generated UTC: `{timestamp}`",
        "",
        "## Current Assets",
        "",
        "| Asset | Path | Current storage evidence | Queue status | Generated status | Current action | Main limitation |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name in PHAGE_ASSET_ORDER:
        review = review_by_name[name]
        asset = assets_by_name.get(name, {})
        storage_evidence = (
            f"{asset.get('size_gb') or 'unknown'} GB; "
            f"latest modified `{asset.get('latest_modified_utc') or 'unknown'}`; "
            f"recently modified `{asset.get('recently_modified') or 'unknown'}`; "
            f"active processes `{asset.get('active_process_count') or 'unknown'}`"
        )
        lines.append(
            "| "
            f"`{name}` | "
            f"`{review.get('storage_path', '')}` | "
            f"{storage_evidence} | "
            f"`{review.get('review_status', '')}` | "
            f"`{asset.get('review_status', 'not detected in generated audit')}` | "
            f"{review.get('next_action', '')} | "
            f"{review.get('limitation', '')} |"
        )

    lines.extend(
        [
            "",
            "## iPHoP Current-State Check",
            "",
            f"- Audit timestamp: `{iphop_summary.get('timestamp_utc', '')}`",
            f"- Status: `{iphop_summary.get('status', '')}`; use state: `{iphop_summary.get('use_state', '')}`",
            f"- Root size: `{iphop_summary.get('iphop_root_size_gb', '')}` GB",
            f"- Active process count: `{iphop_summary.get('active_process_count', '')}`",
            f"- `/current` symlink present: `{bool_text(iphop_summary.get('current_symlink_present'))}`",
            f"- `/current` target: `{iphop_summary.get('current_symlink_target', '')}`",
            (
                f"- Extracted md5 manifest: `{iphop_summary.get('extracted_manifest', '')}` "
                f"with `{iphop_summary.get('extracted_manifest_entry_count', '')}` entries"
            ),
            f"- Safe to use for workspace analysis: `{bool_text(iphop_summary.get('safe_to_use_for_workspace_analysis'))}`",
            f"- Safe to cleanup: `{bool_text(iphop_summary.get('safe_to_cleanup'))}`",
            "",
            "## Promotion Gate",
            "",
            "Promote one of these assets into the shared manifest only after all of the following are true:",
            "",
            "1. A project blueprint or validation plan selects a viral/phage biological question.",
            "2. The route, input type, interpreted output, and expected limitations are recorded.",
            "3. Exact upstream source URL or DOI, version/build, compressed and extracted sizes, and checksum or file-manifest evidence are recorded.",
            "4. License/reuse and citation requirements are reviewed for the selected asset and component databases/models.",
            "5. A small validation or route-compatibility check proves the selected runtime can consume the database.",
            "",
            (
                "Until then, keep these assets in `01_metadata/_shared_databases/unregistered_storage_asset_review.tsv` "
                "as documented external do-not-use records. Their presence should reduce duplicate downloads, "
                "not expand the metagenome workspace scope."
            ),
            "",
            "## Verification Commands",
            "",
            "```bash",
            "python3 09_scripts/28_audit_shared_databases.py --json",
            "python3 09_scripts/36_audit_iphop_staging.py --json",
            "python3 09_scripts/37_write_external_phage_storage_status.py --json",
            "```",
            "",
            (
                "Generated from the unregistered storage review queue, the shared-database unregistered-assets "
                "audit, and the read-only iPHoP staging audit."
            ),
        ]
    )
    return "\n".join(lines) + "\n"


def build_payload(
    review_rows: list[dict[str, str]],
    asset_rows: list[dict[str, str]],
    iphop_summary: dict[str, object],
    timestamp: str,
    output: Path,
    json_output: Path,
) -> dict[str, object]:
    review_by_name = by_asset(review_rows)
    asset_by_name = by_asset(asset_rows)
    documented_external_count = sum(
        1
        for name in PHAGE_ASSET_ORDER
        if review_by_name.get(name, {}).get("review_status") == "DOCUMENTED_EXTERNAL_DO_NOT_USE"
    )
    active_process_asset_count = sum(
        1
        for name in PHAGE_ASSET_ORDER
        if int(asset_by_name.get(name, {}).get("active_process_count") or 0) > 0
    )
    recently_modified_asset_count = sum(
        1
        for name in PHAGE_ASSET_ORDER
        if asset_by_name.get(name, {}).get("recently_modified") == "True"
    )
    generated_status_mismatch_count = sum(
        1
        for name in PHAGE_ASSET_ORDER
        if asset_by_name.get(name, {}).get("review_status") != review_by_name.get(name, {}).get("review_status")
    )
    warning_count = (
        len(PHAGE_ASSET_ORDER)
        - documented_external_count
        + active_process_asset_count
        + recently_modified_asset_count
        + generated_status_mismatch_count
    )
    return {
        "summary": {
            "status": "PASS" if warning_count == 0 else "PASS_WITH_LIMITATIONS",
            "timestamp_utc": timestamp,
            "output": str(output),
            "json_output": str(json_output),
            "phage_asset_count": len(PHAGE_ASSET_ORDER),
            "documented_external_count": documented_external_count,
            "generated_status_mismatch_count": generated_status_mismatch_count,
            "active_process_asset_count": active_process_asset_count,
            "recently_modified_asset_count": recently_modified_asset_count,
            "iphop_status": iphop_summary.get("status", ""),
            "iphop_use_state": iphop_summary.get("use_state", ""),
            "iphop_safe_to_use_for_workspace_analysis": bool(iphop_summary.get("safe_to_use_for_workspace_analysis")),
            "iphop_safe_to_cleanup": bool(iphop_summary.get("safe_to_cleanup")),
            "error_count": 0,
            "warning_count": warning_count,
            "cleanup_candidate_count": 0,
        }
    }


def main() -> int:
    args = parse_args()
    review_rows = read_tsv(
        args.review,
        {"asset_name", "storage_path", "review_status", "next_action", "limitation"},
    )
    asset_rows = read_tsv(
        args.unregistered_assets,
        {"asset_name", "size_gb", "latest_modified_utc", "recently_modified", "active_process_count", "review_status"},
    )
    iphop_summary = read_iphop_audit(args.iphop_audit)
    timestamp = now_utc()
    report = render_report(review_rows, asset_rows, iphop_summary, timestamp)
    payload = build_payload(review_rows, asset_rows, iphop_summary, timestamp, args.output, args.json_output)
    if not args.no_write:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report)
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        args.json_output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Generate WGS manuscript-ready tables and figures from existing evidence.

This helper does not run analyses. It converts existing WGS workspace audits,
route assertions, and the bounded Snippy validation output into reusable
reporting assets for future project writeups.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError as exc:  # pragma: no cover - depends on local environment
    plt = None
    MATPLOTLIB_ERROR = exc
else:
    MATPLOTLIB_ERROR = None


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROUTE_STATUS = ROOT / "08_reports" / "workspace_readiness" / "route_validation_status.md"
DEFAULT_AUDIT_JSON = ROOT / "08_reports" / "workspace_readiness" / "wgs_workspace_audit.json"
DEFAULT_QUESTION_MATRIX = ROOT / "01_metadata" / "_workspace_capabilities" / "wgs_biological_question_matrix.tsv"
DEFAULT_SNIPPY_RESULT_DIR = ROOT / "07_results" / "_validation" / "bactopia_snippy_cohort" / "results"
DEFAULT_SNIPPY_ASSERTION = ROOT / "08_reports" / "workspace_readiness" / "bactopia_snippy_cohort_assertion.json"
LOCAL_STYLE = ROOT / "templates" / "figures" / "manuscript_figure_style.mplstyle"
METAGENOME_STYLE = ROOT.parent / "metagenome" / "templates" / "figures" / "manuscript_figure_style.mplstyle"

READY_COLOR = "#0f766e"
ATTENTION_COLOR = "#f59e0b"
BLOCKED_COLOR = "#dc2626"
NEUTRAL_COLOR = "#64748b"
GRID_COLOR = "#e2e8f0"
PALETTE = ["#2563eb", "#0f766e", "#c2410c", "#7c3aed", "#ca8a04", "#0891b2", "#be123c"]


def default_outdir() -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return ROOT / "08_reports" / "manuscript_synthesis" / f"wgs_readiness_{stamp}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=default_outdir(), help="Output directory for report assets.")
    parser.add_argument("--audit-json", type=Path, default=DEFAULT_AUDIT_JSON, help="WGS workspace audit JSON.")
    parser.add_argument("--route-status", type=Path, default=DEFAULT_ROUTE_STATUS, help="Route validation status Markdown.")
    parser.add_argument("--question-matrix", type=Path, default=DEFAULT_QUESTION_MATRIX, help="WGS question matrix TSV.")
    parser.add_argument("--snippy-result-dir", type=Path, default=DEFAULT_SNIPPY_RESULT_DIR, help="Snippy validation result root.")
    parser.add_argument("--snippy-assertion-json", type=Path, default=DEFAULT_SNIPPY_ASSERTION, help="Snippy assertion JSON.")
    parser.add_argument("--snippy-distance-tsv", type=Path, help="Override core-snp.distance.tsv path.")
    parser.add_argument("--formats", nargs="+", default=["png", "svg"], choices=["png", "svg", "pdf"], help="Figure formats.")
    parser.add_argument("--force", action="store_true", help="Allow writing into a non-empty output directory.")
    parser.add_argument("--json", action="store_true", help="Print a machine-readable run summary.")
    return parser.parse_args()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def resolve_input(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def resolve_output(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def require_file(path: Path, label: str) -> None:
    if not path.is_file():
        raise SystemExit(f"{label} does not exist or is not a file: {path}")


def read_json(path: Path) -> dict[str, object]:
    require_file(path, "JSON input")
    return json.loads(path.read_text())


def read_tsv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    require_file(path, "TSV input")
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        return list(reader.fieldnames or []), list(reader)


def write_tsv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, delimiter="\t", fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def prepare_outdir(outdir: Path, force: bool) -> None:
    if outdir.exists() and any(outdir.iterdir()) and not force:
        raise SystemExit(f"Output directory is not empty; use --force to update it: {outdir}")
    outdir.mkdir(parents=True, exist_ok=True)


def apply_style() -> str:
    if plt is None:
        raise SystemExit(f"matplotlib is required for figure generation: {MATPLOTLIB_ERROR}")
    for style in (LOCAL_STYLE, METAGENOME_STYLE):
        if style.exists():
            plt.style.use(str(style))
            return rel(style)
    return "matplotlib_default"


def strip_md_cell(value: str) -> str:
    value = value.strip().strip("|").strip()
    if value.startswith("`") and value.endswith("`") and len(value) >= 2:
        value = value[1:-1]
    return value.replace("`", "").strip()


def parse_route_status(path: Path) -> list[dict[str, str]]:
    require_file(path, "Route status Markdown")
    rows: list[dict[str, str]] = []
    for line in path.read_text().splitlines():
        if not line.startswith("|"):
            continue
        cells = [strip_md_cell(cell) for cell in line.strip().strip("|").split("|")]
        if len(cells) < 5 or cells[0] == "Route" or set(cells[0]) == {"-"}:
            continue
        if cells[0].startswith("---"):
            continue
        assertion = "" if cells[4].lower().startswith("none") else cells[4]
        rows.append(
            {
                "route_label": cells[0],
                "pin": cells[1],
                "route_status": cells[2],
                "result_dir": cells[3],
                "assertion_json": assertion,
            }
        )
    if not rows:
        raise SystemExit(f"No route rows found in {path}")
    return rows


def enrich_route_rows(rows: list[dict[str, str]], warnings: list[dict[str, str]]) -> list[dict[str, object]]:
    enriched: list[dict[str, object]] = []
    for row in rows:
        result_path = resolve_input(Path(row["result_dir"])) if row.get("result_dir") else Path("")
        assertion_text = row.get("assertion_json", "")
        assertion_path = resolve_input(Path(assertion_text)) if assertion_text else None
        assertion_status = "NO_ASSERTION"
        route = ""
        nonempty_file_count = ""
        check_count = 0
        passed_check_count = 0
        limitation = "No technical PASS is claimed for this route row."
        if assertion_path:
            if assertion_path.is_file():
                data = json.loads(assertion_path.read_text())
                assertion_status = str(data.get("status", "UNKNOWN"))
                route = str(data.get("route", ""))
                nonempty_file_count = str(data.get("nonempty_file_count", ""))
                checks = data.get("checks", [])
                if isinstance(checks, list):
                    check_count = len(checks)
                    passed_check_count = sum(1 for check in checks if isinstance(check, dict) and check.get("pass") is True)
                limitation = str(data.get("limitation", limitation))
            else:
                warnings.append(
                    {
                        "severity": "WARN",
                        "topic": "route_assertion_missing",
                        "message": f"Assertion listed but missing: {assertion_path}",
                    }
                )
                assertion_status = "MISSING"
        elif "BLOCKED" not in row.get("route_status", ""):
            warnings.append(
                {
                    "severity": "WARN",
                    "topic": "route_assertion_absent",
                    "message": f"No assertion JSON listed for route: {row.get('route_label', '')}",
                }
            )

        enriched.append(
            {
                "route_label": row.get("route_label", ""),
                "route": route or row.get("route_label", ""),
                "pin": row.get("pin", ""),
                "route_status": row.get("route_status", ""),
                "assertion_status": assertion_status,
                "result_dir": row.get("result_dir", ""),
                "result_dir_exists": str(bool(result_path and result_path.exists())),
                "assertion_json": assertion_text,
                "assertion_json_exists": str(bool(assertion_path and assertion_path.exists())),
                "nonempty_file_count": nonempty_file_count,
                "check_count": check_count,
                "passed_check_count": passed_check_count,
                "limitation": limitation,
            }
        )
    return enriched


def question_bucket(status: str) -> str:
    if status.startswith("TECHNICAL"):
        return "technical_validated"
    if "NEEDS" in status or "LOCAL_CANDIDATE" in status or "LOCAL_DB" in status or "CANDIDATE" in status:
        return "needs_review"
    if status.startswith("PARTIAL"):
        return "partial_or_limited"
    if status.startswith("BOOTSTRAPPED"):
        return "bootstrapped"
    if status.startswith("READY") or status.startswith("REGISTERED") or status.startswith("SHARED_DB_AVAILABLE"):
        return "ready_or_registered"
    return "other"


def build_question_coverage(rows: list[dict[str, str]]) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    by_family: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_family[row.get("question_family", "unknown")].append(row)

    family_rows: list[dict[str, object]] = []
    for family in sorted(by_family):
        current = by_family[family]
        buckets = Counter(question_bucket(row.get("readiness_status", "")) for row in current)
        attention = buckets["needs_review"] + buckets["partial_or_limited"] + buckets["bootstrapped"]
        ready = buckets["technical_validated"] + buckets["ready_or_registered"]
        ready_ids = [
            row.get("question_id", "")
            for row in current
            if question_bucket(row.get("readiness_status", "")) in {"technical_validated", "ready_or_registered"}
        ]
        attention_ids = [
            row.get("question_id", "")
            for row in current
            if question_bucket(row.get("readiness_status", "")) in {"needs_review", "partial_or_limited", "bootstrapped"}
        ]
        family_rows.append(
            {
                "question_family": family,
                "total_questions": len(current),
                "technical_validated": buckets["technical_validated"],
                "ready_or_registered": buckets["ready_or_registered"],
                "needs_review": buckets["needs_review"],
                "partial_or_limited": buckets["partial_or_limited"],
                "bootstrapped": buckets["bootstrapped"],
                "other": buckets["other"],
                "ready_or_validated_total": ready,
                "attention_total": attention,
                "ready_question_ids": ";".join(ready_ids),
                "attention_question_ids": ";".join(attention_ids),
            }
        )

    status_counts = Counter(row.get("readiness_status", "UNKNOWN") for row in rows)
    status_rows = [{"readiness_status": status, "count": count} for status, count in sorted(status_counts.items())]
    return family_rows, status_rows


def find_snippy_distance(args: argparse.Namespace, warnings: list[dict[str, str]]) -> Path | None:
    if args.snippy_distance_tsv:
        candidate = resolve_input(args.snippy_distance_tsv)
        if not candidate.is_file():
            warnings.append({"severity": "WARN", "topic": "snippy_distance_missing", "message": f"Missing override TSV: {candidate}"})
            return None
        return candidate

    assertion_path = resolve_input(args.snippy_assertion_json)
    if assertion_path.is_file():
        data = json.loads(assertion_path.read_text())
        route_details = data.get("route_details", {})
        if isinstance(route_details, dict) and route_details.get("snippy_distance_matrix"):
            candidate = resolve_input(Path(str(route_details["snippy_distance_matrix"])))
            if candidate.is_file():
                return candidate
            warnings.append({"severity": "WARN", "topic": "snippy_distance_missing", "message": f"Assertion TSV is missing: {candidate}"})

    result_dir = resolve_input(args.snippy_result_dir)
    candidates = [path for path in result_dir.glob("bactopia-runs/snippy*/core-snp.distance.tsv") if path.is_file()]
    if candidates:
        return max(candidates, key=lambda path: path.stat().st_mtime)
    warnings.append({"severity": "WARN", "topic": "snippy_distance_missing", "message": f"No core-snp.distance.tsv found under {result_dir}"})
    return None


def read_distance_matrix(path: Path) -> tuple[list[str], list[list[int]], str]:
    require_file(path, "Snippy distance matrix")
    with path.open(newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        header = next(reader, None)
        if not header or len(header) < 3:
            raise SystemExit(f"Snippy distance matrix has an invalid header: {path}")
        tool_label = header[0]
        labels = header[1:]
        matrix: list[list[int]] = []
        row_labels: list[str] = []
        for line_no, row in enumerate(reader, start=2):
            if len(row) != len(header):
                raise SystemExit(f"Line {line_no} in {path} has {len(row)} fields, expected {len(header)}")
            row_labels.append(row[0])
            try:
                matrix.append([int(float(value)) for value in row[1:]])
            except ValueError as exc:
                raise SystemExit(f"Line {line_no} in {path} contains a non-numeric distance: {exc}") from exc
    if row_labels != labels:
        raise SystemExit(f"Snippy distance matrix row labels do not match column labels: {path}")
    return labels, matrix, tool_label


def build_pairwise_distance_rows(labels: list[str], matrix: list[list[int]]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for i, sample_a in enumerate(labels):
        for j in range(i + 1, len(labels)):
            distance = matrix[i][j]
            relation = "zero_distance" if distance == 0 else "low_distance_1_5" if distance <= 5 else "higher_distance"
            rows.append({"sample_a": sample_a, "sample_b": labels[j], "snp_distance": distance, "relation": relation})
    return sorted(rows, key=lambda row: (int(row["snp_distance"]), str(row["sample_a"]), str(row["sample_b"])))


def save_figure(fig, output_prefix: Path, formats: list[str], manifest_rows: list[dict[str, object]], source: str, message: str) -> list[str]:
    written: list[str] = []
    for fmt in formats:
        out = output_prefix.with_suffix(f".{fmt}")
        fig.savefig(out)
        written.append(rel(out))
        manifest_rows.append({"asset_path": rel(out), "asset_type": "figure", "source_paths": source, "limitation": message})
    plt.close(fig)
    return written


def plot_route_readiness(rows: list[dict[str, object]], output_prefix: Path, formats: list[str], manifest_rows: list[dict[str, object]]) -> list[str]:
    labels = [f"{row['route_label']}\n{row['pin']}" for row in rows]
    columns = ["Output", "Assertion", "PASS", "Limits"]
    values: list[list[int]] = []
    for row in rows:
        values.append(
            [
                1 if row.get("result_dir_exists") == "True" else 0,
                1 if row.get("assertion_json_exists") == "True" else 0,
                1 if row.get("assertion_status") == "PASS" else 0,
                1 if row.get("limitation") else 0,
            ]
        )

    fig, ax = plt.subplots(figsize=(8.8, max(3.6, 1.2 + 0.58 * len(rows))))
    image = ax.imshow(values, cmap="YlGnBu", vmin=0, vmax=1, aspect="auto")
    ax.set_title("WGS route evidence map", loc="left", pad=12)
    ax.set_xticks(range(len(columns)), columns)
    ax.set_yticks(range(len(labels)), labels)
    ax.tick_params(length=0)
    for y, row_values in enumerate(values):
        for x, value in enumerate(row_values):
            text_color = "white" if value else "#0f172a"
            ax.text(x, y, "yes" if value else "no", ha="center", va="center", fontsize=8, color=text_color)
    cbar = fig.colorbar(image, ax=ax, fraction=0.034, pad=0.02)
    cbar.set_label("Evidence present")
    fig.text(0.01, 0.01, "Technical route readiness only; project-specific biological interpretation is still required.", fontsize=8, color="#475569")
    fig.tight_layout()
    return save_figure(fig, output_prefix, formats, manifest_rows, "route_validation_evidence.tsv", "Technical route evidence map.")


def plot_question_coverage(rows: list[dict[str, object]], output_prefix: Path, formats: list[str], manifest_rows: list[dict[str, object]]) -> list[str]:
    ordered = sorted(rows, key=lambda row: (-int(row["total_questions"]), str(row["question_family"])))
    families = [str(row["question_family"]) for row in ordered]
    ready = [int(row["ready_or_validated_total"]) for row in ordered]
    attention = [int(row["attention_total"]) for row in ordered]
    other = [int(row["other"]) for row in ordered]
    y = list(range(len(ordered)))

    fig, ax = plt.subplots(figsize=(9.2, max(3.8, 1.2 + 0.38 * len(ordered))))
    ax.barh(y, ready, color=READY_COLOR, label="ready/validated")
    ax.barh(y, attention, left=ready, color=ATTENTION_COLOR, label="needs decision")
    ax.barh(y, other, left=[a + b for a, b in zip(ready, attention)], color=NEUTRAL_COLOR, label="other")
    ax.set_yticks(y, families)
    ax.invert_yaxis()
    ax.set_xlabel("Biological questions")
    ax.set_title("WGS biological-question coverage", loc="left", pad=12)
    ax.grid(axis="x", color=GRID_COLOR)
    ax.legend(loc="lower right")
    for idx, total in enumerate(int(row["total_questions"]) for row in ordered):
        ax.text(total + 0.05, idx, str(total), va="center", fontsize=8)
    fig.tight_layout()
    return save_figure(fig, output_prefix, formats, manifest_rows, "biological_question_coverage.tsv", "Coverage summary from the WGS question matrix.")


def plot_snippy_heatmap(
    labels: list[str],
    matrix: list[list[int]],
    source_path: Path,
    output_prefix: Path,
    formats: list[str],
    manifest_rows: list[dict[str, object]],
) -> list[str]:
    width = max(6.0, min(13.0, 2.6 + 0.55 * len(labels)))
    height = max(5.0, min(12.0, 2.2 + 0.45 * len(labels)))
    fig, ax = plt.subplots(figsize=(width, height))
    image = ax.imshow(matrix, cmap="YlGnBu", aspect="equal")
    ax.set_title("Bactopia Snippy validation SNP distances", loc="left", pad=12)
    ax.set_xticks(range(len(labels)), labels, rotation=90)
    ax.set_yticks(range(len(labels)), labels)
    ax.tick_params(length=0)
    max_distance = max(max(row) for row in matrix) if matrix else 0
    if len(labels) <= 12:
        for i, row in enumerate(matrix):
            for j, value in enumerate(row):
                text_color = "white" if max_distance and value > max_distance * 0.55 else "#0f172a"
                ax.text(j, i, str(value), ha="center", va="center", fontsize=7, color=text_color)
    cbar = fig.colorbar(image, ax=ax, fraction=0.034, pad=0.02)
    cbar.set_label("SNP distance")
    fig.text(0.01, 0.01, "Fixture validation only; do not infer outbreak thresholds from these distances.", fontsize=8, color="#475569")
    fig.tight_layout()
    return save_figure(fig, output_prefix, formats, manifest_rows, rel(source_path), "Snippy fixture SNP distance heatmap; not biological outbreak validation.")


def write_methods_skeleton(
    path: Path,
    audit: dict[str, object],
    route_rows: list[dict[str, object]],
    question_rows: list[dict[str, object]],
    snippy_pair_rows: list[dict[str, object]],
    generated_assets: list[str],
    warnings: list[dict[str, str]],
    command: str,
) -> None:
    route_pass = sum(1 for row in route_rows if row.get("assertion_status") == "PASS")
    attention = sum(int(row.get("attention_total", 0)) for row in question_rows)
    closest = snippy_pair_rows[:5]
    lines = [
        "# WGS Manuscript Reporting Starter",
        "",
        "Status: `REPORTING_ASSETS_READY_WITH_LIMITATIONS`",
        f"Generated UTC: `{now_utc()}`",
        f"Command: `{command}`",
        "",
        "## Evidence Summary",
        "",
        f"- Workspace audit status: `{audit.get('status', 'UNKNOWN')}`",
        f"- Technical route assertions with PASS: `{route_pass}`",
        f"- Biological-question families summarized: `{len(question_rows)}`",
        f"- Question rows still needing review/limits/templates: `{attention}`",
        "",
        "## Methods Text Starter",
        "",
        "Bacterial WGS analyses should be selected from the workspace biological-question matrix before execution. "
        "The current reusable routes are Bactopia for broad isolate WGS analysis, nf-core/bacass for bacterial "
        "assembly and annotation validation, nf-core/bactmap for reference mapping compatibility checks, and "
        "Bactopia Snippy for bounded cohort SNP/tree generation. Exact project commands, workflow pins, "
        "container profile, database paths, and output assertions must be reported for the interpreted run.",
        "",
        "## Results Text Starter",
        "",
        "The workspace currently has technical route evidence for core bacterial WGS tasks and a bounded Snippy "
        "cohort fixture that produced core SNP distances and IQ-TREE output. These results show that the local "
        "routes can execute and produce expected file classes; they do not establish organism-specific biological "
        "thresholds, outbreak clusters, or phenotype predictions.",
        "",
        "## Snippy Distance Notes",
        "",
    ]
    if closest:
        lines.append("Closest fixture pairs by SNP distance:")
        for row in closest:
            lines.append(f"- `{row['sample_a']}` vs `{row['sample_b']}`: `{row['snp_distance']}` SNPs")
    else:
        lines.append("- No Snippy distance matrix was available; the SNP heatmap was skipped.")
    lines.extend(
        [
            "",
            "## Limitations To Carry Forward",
            "",
            "- Route PASS values are technical assertions, not biological validation.",
            "- The Snippy cohort fixture is not an outbreak-threshold truth set.",
            "- AMR, virulence, plasmid, prophage, defense, and taxonomy claims require database/version review.",
            "- A real project still needs sample metadata, route decisions, database decisions, and output assertions.",
            "",
            "## Generated Assets",
            "",
        ]
    )
    for asset in generated_assets:
        lines.append(f"- `{asset}`")
    if warnings:
        lines.extend(["", "## Warnings", ""])
        for warning in warnings:
            lines.append(f"- `{warning['topic']}`: {warning['message']}")
    path.write_text("\n".join(lines) + "\n")


def main() -> int:
    args = parse_args()
    outdir = resolve_output(args.outdir)
    prepare_outdir(outdir, args.force)
    style_source = apply_style()

    audit_path = resolve_input(args.audit_json)
    question_matrix_path = resolve_input(args.question_matrix)
    route_status_path = resolve_input(args.route_status)
    audit = read_json(audit_path)
    _, matrix_rows = read_tsv(question_matrix_path)

    warnings: list[dict[str, str]] = []
    route_rows = enrich_route_rows(parse_route_status(route_status_path), warnings)
    coverage_rows, status_rows = build_question_coverage(matrix_rows)

    manifest_rows: list[dict[str, object]] = []
    generated_assets: list[str] = []

    route_tsv = outdir / "route_validation_evidence.tsv"
    write_tsv(
        route_tsv,
        [
            "route_label",
            "route",
            "pin",
            "route_status",
            "assertion_status",
            "result_dir",
            "result_dir_exists",
            "assertion_json",
            "assertion_json_exists",
            "nonempty_file_count",
            "check_count",
            "passed_check_count",
            "limitation",
        ],
        route_rows,
    )
    generated_assets.append(rel(route_tsv))
    manifest_rows.append({"asset_path": rel(route_tsv), "asset_type": "table", "source_paths": rel(route_status_path), "limitation": "Technical route evidence only."})

    coverage_tsv = outdir / "biological_question_coverage.tsv"
    write_tsv(
        coverage_tsv,
        [
            "question_family",
            "total_questions",
            "technical_validated",
            "ready_or_registered",
            "needs_review",
            "partial_or_limited",
            "bootstrapped",
            "other",
            "ready_or_validated_total",
            "attention_total",
            "ready_question_ids",
            "attention_question_ids",
        ],
        coverage_rows,
    )
    generated_assets.append(rel(coverage_tsv))
    manifest_rows.append({"asset_path": rel(coverage_tsv), "asset_type": "table", "source_paths": rel(question_matrix_path), "limitation": "Matrix readiness does not replace project-specific review."})

    status_tsv = outdir / "biological_question_status_counts.tsv"
    write_tsv(status_tsv, ["readiness_status", "count"], status_rows)
    generated_assets.append(rel(status_tsv))
    manifest_rows.append({"asset_path": rel(status_tsv), "asset_type": "table", "source_paths": rel(question_matrix_path), "limitation": "Readiness-status rollup only."})

    generated_assets.extend(plot_route_readiness(route_rows, outdir / "figure_route_readiness", args.formats, manifest_rows))
    generated_assets.extend(plot_question_coverage(coverage_rows, outdir / "figure_question_coverage", args.formats, manifest_rows))

    snippy_pair_rows: list[dict[str, object]] = []
    snippy_distance = find_snippy_distance(args, warnings)
    if snippy_distance:
        labels, matrix, tool_label = read_distance_matrix(snippy_distance)
        snippy_pair_rows = build_pairwise_distance_rows(labels, matrix)
        snippy_tsv = outdir / "snippy_snp_distance_summary.tsv"
        write_tsv(snippy_tsv, ["sample_a", "sample_b", "snp_distance", "relation"], snippy_pair_rows)
        generated_assets.append(rel(snippy_tsv))
        manifest_rows.append(
            {
                "asset_path": rel(snippy_tsv),
                "asset_type": "table",
                "source_paths": rel(snippy_distance),
                "limitation": f"{tool_label}; fixture validation only, not outbreak biology.",
            }
        )
        generated_assets.extend(plot_snippy_heatmap(labels, matrix, snippy_distance, outdir / "figure_snippy_snp_distance_heatmap", args.formats, manifest_rows))

    warnings_tsv = outdir / "warnings.tsv"
    if not warnings:
        warnings.append({"severity": "OK", "topic": "none", "message": "No warnings were raised by the reporting generator."})
    write_tsv(warnings_tsv, ["severity", "topic", "message"], warnings)
    generated_assets.append(rel(warnings_tsv))

    command = "python3 " + " ".join(sys.argv)
    skeleton = outdir / "manuscript_methods_results_skeleton.md"
    write_methods_skeleton(skeleton, audit, route_rows, coverage_rows, snippy_pair_rows, generated_assets, warnings, command)
    generated_assets.append(rel(skeleton))
    manifest_rows.append({"asset_path": rel(skeleton), "asset_type": "markdown", "source_paths": f"{rel(audit_path)};{rel(route_status_path)};{rel(question_matrix_path)}", "limitation": "Starter text requires project-specific editing before manuscript use."})

    manifest = outdir / "figure_source_manifest.tsv"
    write_tsv(manifest, ["asset_path", "asset_type", "source_paths", "limitation"], manifest_rows)
    generated_assets.append(rel(manifest))

    summary = {
        "status": "PASS_WITH_LIMITATIONS",
        "generated_utc": now_utc(),
        "outdir": rel(outdir),
        "style_source": style_source,
        "asset_count": len(generated_assets),
        "warning_count": sum(1 for warning in warnings if warning["severity"] != "OK"),
        "assets": generated_assets,
    }
    summary_path = outdir / "wgs_manuscript_asset_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"STATUS\t{summary['status']}")
        print(f"OUTDIR\t{rel(outdir)}")
        print(f"ASSETS\t{summary['asset_count']}")
        print(f"WARNINGS\t{summary['warning_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

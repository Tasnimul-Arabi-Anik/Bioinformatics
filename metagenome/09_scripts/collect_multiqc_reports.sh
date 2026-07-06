#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage: bash 09_scripts/collect_multiqc_reports.sh [--copy]

Finds MultiQC HTML reports under 07_results and links them into
08_reports/multiqc_index/. By default it creates symlinks. With --copy, it
copies report HTML files instead.
USAGE
}

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="link"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --copy)
            MODE="copy"
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "ERROR: Unknown argument: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

RESULTS_DIR="$ROOT_DIR/07_results"
INDEX_DIR="$ROOT_DIR/08_reports/multiqc_index"
INDEX_TSV="$INDEX_DIR/index.tsv"
mkdir -p "$INDEX_DIR"

printf 'project\tpipeline\treport_path\n' > "$INDEX_TSV"

count=0
while IFS= read -r -d '' report; do
    rel="${report#"$RESULTS_DIR"/}"
    project="${rel%%/*}"
    rest="${rel#*/}"
    pipeline="${rest%%/*}"
    if [[ "$project" == "$rel" ]]; then
        project="unknown"
        pipeline="unknown"
    elif [[ "$pipeline" == "$rest" ]]; then
        pipeline="unknown"
    fi

    safe_name="${rel//\//__}"
    dest="$INDEX_DIR/$safe_name"
    if [[ "$MODE" == "copy" ]]; then
        cp "$report" "$dest"
    else
        if [[ -e "$dest" && ! -L "$dest" ]]; then
            echo "WARNING: Not overwriting non-symlink: $dest" >&2
            continue
        fi
        ln -sfn "$report" "$dest"
    fi
    printf '%s\t%s\t%s\n' "$project" "$pipeline" "$dest" >> "$INDEX_TSV"
    count=$((count + 1))
done < <(find "$RESULTS_DIR" -type f \( -iname '*multiqc*.html' -o -iname 'multiqc_report.html' \) -print0)

echo "Indexed $count MultiQC report(s) in $INDEX_TSV"


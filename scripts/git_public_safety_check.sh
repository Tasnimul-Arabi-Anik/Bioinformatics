#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

if ! git diff --cached --quiet --; then
  :
else
  echo "No staged files. Stage intended control files before running the final safety check." >&2
  exit 0
fi

unsafe_path_regex='(^|/)(00_raw|02_samplesheets|07_results|10_logs|work|tool-envs|phageflow-env|\.nextflow)(/|$)|(^|/)04_workflows(/|$)|(^|/)03_databases/[^/]+'
unsafe_ext_regex='\.(fastq|fq|bam|sam|cram|bai|crai|vcf|bcf|fa|fna|fasta|faa|ffn|gff|gff3|gbk|gbff|tar|tgz|zip|gz|bz2|xz|7z|sqlite|sqlite3|db|dmnd|k2d|h5|hdf5|so|html|png|jpg|jpeg|pdf|svg)$'
secret_regex='((api[_-]?key|secret|password|passwd|private[_-]?key)[[:space:]]*[:=]|BEGIN [A-Z ]*PRIVATE KEY)'
max_bytes=$((5 * 1024 * 1024))

fail=0

while IFS= read -r -d '' path; do
  if [[ "$path" =~ $unsafe_path_regex ]]; then
    case "$path" in
      metagenome/03_databases/README.md|metagenome/03_databases/external_database_inventory.tsv)
        ;;
      wgs/04_workflows/pangenome_phylogeny/docs/*.md|wgs/04_workflows/pangenome_phylogeny/envs/*.yml|wgs/04_workflows/pangenome_phylogeny/scripts/*.py|wgs/04_workflows/pangenome_phylogeny/scripts/*.sh|wgs/04_workflows/pangenome_phylogeny/scripts/*.R|wgs/04_workflows/pangenome_phylogeny/templates/*.tsv)
        ;;
      *)
        echo "UNSAFE staged path: $path" >&2
        fail=1
        ;;
    esac
  fi

  if [[ "$path" =~ $unsafe_ext_regex ]]; then
    echo "UNSAFE staged file extension: $path" >&2
    fail=1
  fi

  if [ -f "$path" ]; then
    size=$(stat -c '%s' "$path")
    if [ "$size" -gt "$max_bytes" ]; then
      echo "UNSAFE staged file over 5 MiB: $path ($size bytes)" >&2
      fail=1
    fi
    if grep -I -E -n "$secret_regex" "$path" >/tmp/bioinfo_secret_scan.$$ 2>/dev/null; then
      echo "POTENTIAL SECRET in staged file: $path" >&2
      sed -n '1,10p' /tmp/bioinfo_secret_scan.$$ >&2
      fail=1
    fi
    rm -f /tmp/bioinfo_secret_scan.$$
  fi
done < <(git diff --cached --name-only -z --diff-filter=ACMR)

if [ "$fail" -ne 0 ]; then
  echo "Public safety check failed." >&2
  exit 1
fi

echo "Public safety check passed."

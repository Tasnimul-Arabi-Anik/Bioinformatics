# Public Release Safety

This repo is intended for public GitHub review, so it must be treated as a
sanitized control repo.

## Never Commit

- Raw or processed sequencing data.
- FASTQ, FASTA, BAM, VCF, GFF, GBK, archive files, database files, and model
  binaries.
- Pipeline work dirs, results, logs, caches, MultiQC HTML reports, and figures
  generated from local analyses.
- Conda environments, tool environments, workflow caches, and downloaded
  external repositories.
- Credentials, tokens, `.env` files, private keys, and private project metadata.

## Allowed

- Reusable scripts and wrappers.
- Templates with placeholder values.
- Capability matrices and public-source registries.
- Command stubs that document reproducible routes.
- Compact Markdown readiness summaries that do not include private data.

## Required Checks Before Commit

```bash
git status --short
bash scripts/git_public_safety_check.sh
git diff --cached --stat
```

If any staged path looks like data, output, cache, database, secret, or private
metadata, unstage it and update `.gitignore` before committing.

## Required Checks Before Push

```bash
git log --oneline --max-count=5
git ls-files | rg '(^|/)(00_raw|02_samplesheets|07_results|10_logs|work|03_databases|04_workflows|tool-envs|\\.nextflow)(/|$)'
git ls-files | rg '\\.(fastq|fq|bam|sam|cram|vcf|fa|fna|fasta|faa|gff|gbk|tar|gz|zip|db|dmnd|k2d|h5|so|html|png|pdf|svg)$'
```

Both `rg` commands should return no unsafe tracked files except explicitly
reviewed small documentation manifests.

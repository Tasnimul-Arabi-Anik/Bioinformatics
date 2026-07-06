# SRA Toolkit Environment Provenance

Created: 2026-07-05

Path: `04_workflows/sra_tools_env`

Environment export: `04_workflows/sra_tools_env_environment.yml`

## Reason

This workspace-local tool environment was added for the selected
`bmicrobiome_brain_health_2026` all-39-run upgrade. The completed primary
record used 29 direct ENA FASTQ runs; the remaining 10 public runs have no
direct ENA FASTQ URLs and require NCBI SRA conversion.

This is not a database. Do not duplicate it under `/mnt/storage/db`.

## Installed Tools

- SRA Toolkit `3.4.1`
- `pigz` `2.8`

## Validation

Version commands:

```bash
04_workflows/sra_tools_env/bin/prefetch --version
04_workflows/sra_tools_env/bin/fasterq-dump --version
04_workflows/sra_tools_env/bin/pigz --version
```

Observed output:

```text
04_workflows/sra_tools_env/bin/prefetch : 3.4.1
04_workflows/sra_tools_env/bin/fasterq-dump : 3.4.1
pigz 2.8
```

## Reuse Rule

Use this environment only when a selected public dataset has SRA-only runs and
direct repository FASTQ URLs are not available. Prefer direct ENA FASTQ URLs
when available because they avoid conversion ambiguity.

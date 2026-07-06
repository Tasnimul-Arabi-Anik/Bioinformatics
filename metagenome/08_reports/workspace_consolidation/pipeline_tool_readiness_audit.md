# Pipeline and Tool Readiness Audit

Status: `PASS_WITH_LIMITATIONS`

Generated: `2026-07-06T11:29:51+00:00`

## Summary

- Routes audited: `4`
- Route statuses: `{'PASS_WITH_LIMITATIONS': 4}`
- Core command errors: `0`
- Route/tool errors: `0`
- Warnings: `2`
- Docker image tags inventoried: `149`
- Unique Docker image IDs: `112`
- Docker cleanup review candidates: `82` tags / `46` unique image IDs

## Command Inventory

| Command | Status | Path | Version |
| --- | --- | --- | --- |
| `java` | `FOUND` | `/home/ai-pc/miniconda3/bin/java` | openjdk version "11.0.1" 2018-10-16 LTS |
| `nextflow` | `FOUND` | `/home/ai-pc/miniconda3/bin/nextflow` | version 24.10.6 build 5937 |
| `docker` | `FOUND` | `/usr/bin/docker` | Docker version 29.1.3, build 29.1.3-0ubuntu3~24.04.2 |
| `mamba` | `FOUND` | `/home/ai-pc/miniconda3/bin/mamba` | 2.5.0 |
| `conda` | `FOUND` | `/home/ai-pc/miniconda3/bin/conda` | conda 26.1.1 |
| `nf-core` | `FOUND` | `/home/ai-pc/Work/Bioinformatics/metagenome/04_workflows/nfcore_cli_env/bin/nf-core` | nf-core, version 4.0.2 |
| `shellcheck` | `FOUND` | `/home/ai-pc/Work/Bioinformatics/metagenome/04_workflows/static_lint_env/bin/shellcheck` | version: 0.11.0 |
| `nucmer` | `FOUND` | `/usr/bin/nucmer` | nucmer |
| `delta-filter` | `FOUND` | `/usr/bin/delta-filter` | USAGE: /usr/bin/delta-filter  [options]  <deltafile> |
| `show-coords` | `FOUND` | `/usr/bin/show-coords` | USAGE: /usr/bin/show-coords  [options]  <deltafile> |

Workspace-local support tools are intentionally lightweight. The `nf-core` CLI is for pipeline inspection and launch-file review; ShellCheck is for Bash linting. Pipeline execution remains through the wrappers, Nextflow, Docker, and the pinned route versions.

## Route Readiness

### taxprofiler

- Status: `PASS_WITH_LIMITATIONS`
- Pinned version: `2.0.0`
- Wrapper ready: `True`
- Workflow cached: `True`
- Route-related Docker images: `8`
- Primary validation: `PASS` / `PASS`
- Primary validation mode: `compatibility`
- Best technical validation: `PASS` `2.0.0` from `08_reports/validation/taxprofiler-2.0.0-compat.json`
- Best technical validation mode: `compatibility`
- Resume evidence: `True`
- Validation basis: `PRIMARY_VERSION_PASS_FROM_COMPATIBILITY_RECORD`
- Technical caveat: Operational pin is backed by a compatibility validation record; see docs/technical_validation_blockers.md for the original blocker and promotion context.
- Next validation action: Use route-specific project and biological gates before interpretation; do not install extra tools or databases by default.
- Biological evidence reports: `3`
- Database note: PlusPF-16 and Zymo positive-control Kraken2 databases have verified /mnt/storage/db copies; real-project database selection still needs blueprint justification.

### mag

- Status: `PASS_WITH_LIMITATIONS`
- Pinned version: `5.4.2`
- Wrapper ready: `True`
- Workflow cached: `True`
- Route-related Docker images: `11`
- Primary validation: `FAIL` / `PASS`
- Primary validation mode: `primary`
- Best technical validation: `PASS` `5.4.2` from `08_reports/validation/mag-5.4.2-compat.json`
- Best technical validation mode: `compatibility`
- Resume evidence: `True`
- Validation basis: `PINNED_VERSION_COMPATIBILITY_PASS`
- Technical caveat: Official primary technical validation did not fully pass, but a bounded compatibility run passed for the same pinned release. This proves technical execution only, not biological accuracy.
- Next validation action: Keep PASS_WITH_LIMITATIONS; rerun primary validation only after the documented blocker is resolved, and do not install databases solely to silence this warning.
- Biological evidence reports: `4`
- Database note: MAG assembly/binning route is runnable; GTDB-Tk R232, CheckM2 v1.1.0, broad BUSCO ODB12 lineages, and linked CheckM1 are staged or linked but remain project-selection gated; CAT and extra MAG resources remain deferred until the biological question requires them.

### ampliseq

- Status: `PASS_WITH_LIMITATIONS`
- Pinned version: `2.17.0`
- Wrapper ready: `True`
- Workflow cached: `True`
- Route-related Docker images: `7`
- Primary validation: `PASS` / `PASS`
- Primary validation mode: `compatibility`
- Best technical validation: `PASS` `2.17.0` from `08_reports/validation/ampliseq-2.17.0-compat.json`
- Best technical validation mode: `compatibility`
- Resume evidence: `True`
- Validation basis: `PRIMARY_VERSION_PASS_FROM_COMPATIBILITY_RECORD`
- Technical caveat: Operational pin is backed by a compatibility validation record; see docs/technical_validation_blockers.md for the original blocker and promotion context.
- Next validation action: Use route-specific project and biological gates before interpretation; do not install extra tools or databases by default.
- Biological evidence reports: `4`
- Database note: Amplicon route is technically and biologically exercised, but primer and reference-database choices remain marker/project-specific.

### funcscan

- Status: `PASS_WITH_LIMITATIONS`
- Pinned version: `3.0.0`
- Wrapper ready: `True`
- Workflow cached: `True`
- Route-related Docker images: `8`
- Primary validation: `FAIL` / `FAIL`
- Primary validation mode: `primary`
- Best technical validation: `PASS` `3.0.0` from `08_reports/validation/funcscan-3.0.0-compat.json`
- Best technical validation mode: `compatibility`
- Resume evidence: `True`
- Validation basis: `PINNED_VERSION_COMPATIBILITY_PASS`
- Technical caveat: Official primary technical validation did not fully pass, but a bounded compatibility run passed for the same pinned release. This proves technical execution only, not biological accuracy.
- Next validation action: Keep PASS_WITH_LIMITATIONS; rerun primary validation only after the documented blocker is resolved, and do not install databases solely to silence this warning.
- Biological evidence reports: `2`
- Database note: AMRFinderPlus 2025-07-16.1 is verified under /mnt/storage/db; CARD/RGI, DeepARG, antiSMASH and other functional databases are deferred unless the project question requires them.

## Issues

- `WARN` `compatibility_validation_used` `mag`: official primary validation for pinned 5.4.2 did not PASS; bounded compatibility PASS is 5.4.2 from /home/ai-pc/Work/Bioinformatics/metagenome/08_reports/validation/mag-5.4.2-compat.json
- `WARN` `compatibility_validation_used` `funcscan`: official primary validation for pinned 3.0.0 did not PASS; bounded compatibility PASS is 3.0.0 from /home/ai-pc/Work/Bioinformatics/metagenome/08_reports/validation/funcscan-3.0.0-compat.json

## Cleanup Position

Docker cleanup candidates are review items only. Docker tags can share layers and image IDs, so do not sum tag sizes as recoverable disk. Do not remove images or run global Docker prune without explicit approval and unrelated-project review.

## Report Files

- JSON: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/pipeline_tool_readiness_audit.json`
- Routes TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/pipeline_tool_readiness_routes.tsv`
- Commands TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/pipeline_tool_readiness_commands.tsv`
- Docker images TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/pipeline_tool_readiness_docker_images.tsv`
- Cleanup candidates TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/pipeline_tool_readiness_cleanup_candidates.tsv`

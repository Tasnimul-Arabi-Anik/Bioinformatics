# AGENTS.md - WGS Bacterial Genomics Workspace Rules

## Mission

This workspace is for reproducible bacterial whole-genome analysis from contigs, isolate paired-end reads, and small same-species cohorts.

Primary routes:

- Bactopia: broad bacterial WGS workflow for QC, assembly, annotation, typing, AMR, sketching, and selected species-specific tools.
- nf-core/bacass: bacterial isolate assembly and annotation validation route.
- nf-core/bactmap: reference mapping, variant calling, pseudogenomes, and phylogeny route.

## Main Rule

Do not build a new full bacterial genomics framework first. Use Bactopia, nf-core pipelines, containerized tools, and small helper scripts.

## Future Agent Start Rule

- Read `docs/future_agent_quickstart.md`, `docs/future_agent_runbook.md`, and `docs/command_index.md` before adding scripts, downloading data, or changing pipeline behavior.
- Use `01_metadata/_workspace_capabilities/wgs_biological_question_matrix.tsv`, `database_tool_registry.tsv`, and `future_agent_task_shortcuts.tsv` before writing one-off analysis code.
- Prefer existing wrappers from `09_scripts/` over new scripts.
- When a new reusable helper is justified, update `docs/command_index.md` and the relevant route documentation in the same change.

## Shared Database Policy

- Canonical databases live under `/mnt/storage/db`.
- This workspace may contain symlinks, manifests, and config references to `/mnt/storage/db`, but should not duplicate large databases.
- Before downloading a database, check `01_metadata/_workspace_capabilities/database_tool_registry.tsv` and audit existing local candidates.
- Record real path, version/build, source URL, reuse terms, checksum or manifest evidence where available, expected disk use, biological question, and interpretation limitation.
- Use `/mnt/storage/db` for WGS, metagenome, phage, and future bioinformatics workspaces.

## Biological Meaningfulness

Do not install or run a tool because it is available. Choose the route from the biological question, input type, expected signal, and interpretable output.

Before adding a tool or database, document:

- What biological question it answers.
- What input it requires.
- What output will be interpreted.
- What database/version makes the result meaningful.
- What known limitation could affect interpretation.

## Do Not Do

- Do not overwrite raw data.
- Do not delete user files.
- Do not hard-code sample names.
- Do not create a web app in this workspace.
- Do not create a large custom framework.
- Do not mix project-specific results into reusable scripts.
- Do not silently ignore missing files.
- Do not assume databases exist without checking.
- Do not place generated outputs outside this workspace unless the user explicitly asks.
- Do not duplicate large databases from `/mnt/storage/db`.
- Do not execute arbitrary author code until it has been inspected and documented.
- Do not report technical success as biological validation.

## Multi-Project Layout

Use project subdirectories:

- `00_raw/<project>/` original data or symlinks to originals
- `01_metadata/<project>/` project metadata and route decisions
- `02_samplesheets/<project>/` generated input sheets
- `06_runs/<project>/<route>/` run records and command stubs
- `07_results/<project>/<route>/` pipeline outputs
- `08_reports/<project>/` assertions, summaries, figures, and interpretation reports

Reusable shared resources stay at top level:

- `03_databases/` symlinks and local database manifests only
- `04_workflows/` Nextflow cache, workflow notes, and optional small helper environments
- `05_configs/` Nextflow configs
- `09_scripts/` helper scripts and wrappers
- `docs/` documentation
- `templates/` reusable templates

## Disk Budget

The WGS workspace budget is 500 GB on the SSD. Large databases belong under `/mnt/storage/db`. Scripts should warn when workspace usage is near the budget and should not automatically delete or prune data.

## Coding Rules

- Bash scripts must use `set -euo pipefail`.
- Python scripts must use `argparse`.
- Scripts must print useful error messages.
- Scripts must be reusable across projects.
- Validate file paths before writing samplesheets.
- Prefer absolute paths in generated samplesheets.
- Do not overwrite generated files unless `--force` is provided.
- Every script must support `--help` or clear usage comments.

## Route Validation Rules

- Run static checks before integration tests.
- Use official small test profiles before real projects.
- Pin every executed pipeline release.
- Record command, workflow version, container/profile, database paths, logs, and output assertions.
- Keep validation data and outputs under `_validation`, not under `00_raw`.
- A workflow `PASS` means technical route readiness only unless a truth set or known biological expectation is documented.

## Biological Question Matrix Rule

Future agents should answer bacterial genomics questions by selecting rows from `01_metadata/_workspace_capabilities/wgs_biological_question_matrix.tsv`.

If a question is absent, add a row before building a new helper. The row must state input, route, required database, interpreted output, status, and limitation.

## Done Means

A task is complete only when:

- Files are created in the correct place.
- Commands are documented.
- Checks pass or missing dependencies are clearly reported.
- The user can run the next command without guessing.

# AGENTS.md - Bioinformatics Control Repo Rules

## Mission

This top-level repo exists so future AI agents and human reviewers can evaluate
the architecture, readiness, and gaps across the metagenome, WGS, and phage
workspaces without downloading local data or databases.

## Start Rule

Always run:

```bash
git status --short
```

Then read:

- `docs/reviewer_start_here.md`
- `docs/public_release_safety.md`
- `docs/nested_repos.md`
- the relevant workspace `AGENTS.md`

## What Belongs In Git

- Reusable scripts and wrappers.
- Documentation, runbooks, and command indexes.
- Templates and small schema-like examples.
- Capability matrices and database registries.
- Validation command stubs and compact Markdown readiness summaries.

## What Must Stay Out Of Git

- Raw sequencing data, assemblies, public downloaded datasets, and samplesheets
  containing project-specific inputs.
- Pipeline outputs, Nextflow work dirs, logs, caches, and reports.
- Conda environments, tool environments, workflow caches, and Docker artifacts.
- Databases or database archives; canonical databases live under `/mnt/storage/db`.
- Credentials, `.env` files, API keys, private hostnames, and unpublished
  sensitive metadata.

## Nested Repositories

Do not vendor nested repositories into this control repo. `phagegenomics/PhageFlow`
and `wgs/04_workflows/PanResistome` remain independent unless explicitly converted
to reviewed submodules.

## Done Means

- `git status --short` is checked before and after changes.
- `bash scripts/git_public_safety_check.sh` passes before any commit intended for
  public GitHub.
- Workspace checks pass or failures are documented.
- New reusable scripts are documented in the relevant workspace command index.

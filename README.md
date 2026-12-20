# Bioinformatics Control Workspace

This repository documents and controls three local bioinformatics workspaces:

| Workspace | Purpose | Primary strategy |
| --- | --- | --- |
| `metagenome/` | Reproducible metagenomics analysis | nf-core pipelines, validation fixtures, public-paper reproduction records |
| `wgs/` | Bacterial whole-genome analysis | Bactopia-first with nf-core/bacass and nf-core/bactmap support |
| `phagegenomics/` | Phage genome analysis | PhageFlow plus shared phage databases and tool environments |

The repository is intentionally a control repo, not a data repo. It tracks
runbooks, helper scripts, templates, capability matrices, validation command
stubs, and compact review summaries. It does not track raw reads, assemblies,
pipeline outputs, workflow caches, conda/tool environments, or databases.

Canonical shared databases live outside git under:

```text
/mnt/storage/db
```

## Reviewer Start

Start with:

```bash
sed -n '1,220p' AGENTS.md
sed -n '1,220p' docs/reviewer_start_here.md
sed -n '1,220p' docs/nested_repos.md
```

Then read the workspace-specific quickstarts:

```bash
sed -n '1,220p' metagenome/docs/future_agent_quickstart.md
sed -n '1,220p' wgs/docs/future_agent_quickstart.md
sed -n '1,220p' phagegenomics/README.md
```

## Safety

Before committing or pushing:

```bash
git status --short
bash scripts/git_public_safety_check.sh
```

Do not push until the staged file list has been reviewed for large files,
generated results, private metadata, credentials, and local-only artifacts.

## BioResearch web application

The [web application](web/README.md) adds a private analysis workbench for supported files and completed measurements. Start with the [project goal](web/PROJECT_GOAL.md), [roadmap](web/ROADMAP.md) and [contribution guide](web/CONTRIBUTING.md). Hosted coding assistants can contribute through reviewed branches using synthetic tests. The repository contains no live project or model connection.

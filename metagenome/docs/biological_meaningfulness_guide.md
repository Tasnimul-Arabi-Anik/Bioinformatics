# Biological Meaningfulness Guide

This workspace should answer biological questions, not simply run every available tool.

## Install Now

Install only the runtime pieces needed to execute selected workflows:

- Java
- Nextflow
- Docker
- nf-core CLI, optional but useful; the workspace-local CLI is `04_workflows/nfcore_cli_env/bin/nf-core`
- ShellCheck, optional for Bash validation; the workspace-local executable is `04_workflows/static_lint_env/bin/shellcheck`

Do not pre-install every nf-core pipeline. The wrappers use `nextflow run nf-core/<pipeline>`, which fetches the selected pipeline when needed. The wrappers set `NXF_HOME` inside `04_workflows/nextflow_home` so fetched workflow assets stay inside this workspace. The nf-core CLI environment is for inspection and launch-file review, and the ShellCheck environment is for Bash linting; neither is a replacement for the wrapper runtime.

## Install Later, When Needed

Large databases and specialized tools should be added only when they serve a specific biological aim.

Use `/mnt/storage/db` as the durable home for justified shared databases, not as
a shopping list. Before staging a new database or specialized tool, record the
biological question, input type, interpreted output, version/build, expected disk
use, source URL, license or reuse terms, and known interpretation limitation in
the shared database manifest or the project database decision manifest.

Examples:

- Use Kraken2/Bracken when you need fast, read-level taxonomic profiles and have a suitable database.
- Use MetaPhlAn when marker-based, species-level profiling is more appropriate than whole-database k-mer classification.
- Use `nf-core/mag` when assemblies and genome bins are biologically relevant, not just because shotgun data exist.
- Use `nf-core/funcscan` when contigs or MAGs are good enough to support ARG, BGC, AMP, or other functional interpretation.
- Use `nf-core/ampliseq` for marker-gene community analysis, but do not compare incompatible regions as if they were the same assay.

## Do Not Install By Default

Avoid installing or downloading these until a project needs them:

- Multiple redundant taxonomic databases
- Large nt/nr-style databases
- Specialized AMR/BGC/AMP databases
- HPC-specific container stacks
- Custom Nextflow pipelines
- Downstream statistics frameworks that are not tied to the current metadata design

The current active-workspace cap is 500 GB. External storage capacity makes
justified database staging easier, but it does not make broad pre-installation
more biologically meaningful. Add the smallest biologically defensible database
first, then expand only when the first result leaves a documented interpretation
gap.

## Decision Checklist

Before a run, answer:

- What is the biological question?
- What sample type and assay produced the data?
- Is the input quality sufficient for this analysis?
- Which output table or report will be interpreted?
- Which database is appropriate for the organism group and environment?
- What negative or ambiguous result would still be meaningful?
- What command, version, and database record will go into methods?

## Practical Starting Choices

For unknown shotgun data:

1. Run basic QC and a small taxonomic profiling route first.
2. Inspect whether host, contaminant, or low-complexity signal dominates.
3. Decide whether assembly and MAG recovery are justified by depth and project goals.
4. Run functional screening only on contigs or MAGs that are long and clean enough to support interpretation.

For amplicon data:

1. Confirm marker, primers, orientation, and sequencing layout.
2. Do not mix 16S, ITS, 18S, and CO1 in one ordinary run.
3. Choose a reference database matching the marker and target biology.

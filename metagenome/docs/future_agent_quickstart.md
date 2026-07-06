# Future Agent Quickstart

Status: `BOUNDED_NFCORE_READY_WITH_DEFERRED_INSTALL_GATES`

Last updated: `2026-07-06`

## Five-Minute Start

Run the light checks first:

```bash
bash 09_scripts/00_check_system.sh
python3 09_scripts/40_audit_future_agent_readiness.py --json
python3 09_scripts/33_audit_comprehensive_workspace_readiness.py --json
python3 09_scripts/30_audit_pipeline_tool_readiness.py --json
python3 09_scripts/28_audit_shared_databases.py --json
```

Then read the concise capability files before browsing old reports:

```bash
column -t -s $'\t' 01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv | less -S
column -t -s $'\t' 01_metadata/_workspace_capabilities/database_tool_shortcuts.tsv | less -S
column -t -s $'\t' 01_metadata/_workspace_capabilities/future_agent_task_shortcuts.tsv | less -S
```

## Default Next Step

Do not change the goal just to continue setup. First run the comprehensive readiness roll-up, then use the shortcut matrix to choose the next practical step.

If no real project, named validation target, or named publication upgrade exists, stop setup and refresh audits instead of downloading databases, adding pipelines, or rerunning completed records.

## What Is Already Useful

Primary nf-core routes are ready with documented limitations:

| Route | Default pin | Main use |
| --- | --- | --- |
| `taxprofiler` | `2.0.0` | Shotgun taxonomic profiling with Kraken2/Bracken or MetaPhlAn |
| `mag` | `5.4.2` | Assembly, binning, MAG recovery |
| `ampliseq` | `2.17.0` | 16S/ITS/18S/CO1 amplicons |
| `funcscan` | `3.0.0` | AMR/BGC/AMP screening from contigs or MAGs |

Core shared assets already exist under `/mnt/storage/db` or workspace database sheets, including PlusPF-16 Kraken2/Bracken, MetaPhlAn Jan 2025, AMRFinderPlus, GTDB-Tk R232, CheckM2, BUSCO ODB12, Greengenes2 DADA2, and mock-validation controls.

## Default Flow For A Real Project

```bash
python3 09_scripts/23_create_project_blueprint.py --project <project>
python3 09_scripts/24_audit_project_blueprint.py --project <project>
python3 09_scripts/05_project_readiness_audit.py --project <project>
```

Fill route and database decisions before generating samplesheets or launching pipelines.

## Storage Policy

- Keep raw real-project data under `00_raw/<project>/` or symlink large external files with provenance.
- Keep public validation/reproduction data under validation or reproduction folders, not `00_raw`.
- Keep large databases under `/mnt/storage/db`.
- Keep pipeline caches and small helper environments under `04_workflows`.
- Do not delete, prune, move, or deduplicate without explicit approval.

## Overengineering Guard

Stop and do not add code or databases if an existing wrapper and helper already answer the route, the biological question does not require a new database/tool, or the output would be technically successful but biologically uninterpretable.

# Future Agent Runbook

## Start

```bash
bash 09_scripts/00_check_system.sh
python3 09_scripts/40_audit_future_agent_readiness.py --json
python3 09_scripts/33_audit_comprehensive_workspace_readiness.py --json
```

Read the capability matrices before writing new scripts:

```bash
column -t -s $'\t' 01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv | less -S
column -t -s $'\t' 01_metadata/_workspace_capabilities/database_tool_shortcuts.tsv | less -S
column -t -s $'\t' 01_metadata/_workspace_capabilities/future_agent_task_shortcuts.tsv | less -S
```

## New Real Project

```bash
python3 09_scripts/23_create_project_blueprint.py --project <project>
python3 09_scripts/24_audit_project_blueprint.py --project <project>
python3 09_scripts/05_project_readiness_audit.py --project <project>
```

Fill `01_metadata/<project>/master_metadata.csv`, `project_route_decisions.tsv`, and `database_decision_manifest.tsv` before writing samplesheets or launching workflows.

## Pipeline Order

For shotgun projects, start with a bounded taxprofiler pilot. Only move to MAG recovery or functional screening when the biological question, input quality, database choice, and interpretation limitations are documented.

For amplicon projects, document marker, primer, region, singleton policy, and taxonomy reference before running ampliseq.

## Assertions

Run the relevant assertion helper after each workflow before interpretation. Technical output presence is not biological validation.

## Databases

Use `/mnt/storage/db` as the canonical shared database root. Update `docs/shared_database_update_runbook.md` and the shared database manifests before adding or updating large databases.

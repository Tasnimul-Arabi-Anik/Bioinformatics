# Command Index

Use this index before writing new metagenome helper code.

## Fast Capability Lookup

| File | Purpose |
| --- | --- |
| `docs/future_agent_quickstart.md` | Short setup entrypoint with overengineering guards and default real-project flow. |
| `01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv` | Supported analysis types, readiness, route/tool/database, validation evidence, and gates. |
| `01_metadata/_workspace_capabilities/database_tool_shortcuts.tsv` | Ready, gated, source-screened, and external database/tool assets. |
| `01_metadata/_workspace_capabilities/future_agent_task_shortcuts.tsv` | Common task-to-command shortcuts. |

## Workspace and Static Checks

| Script | Purpose |
| --- | --- |
| `09_scripts/00_check_system.sh` | Check core commands, workspace folders, disk use, and shared database root. |
| `09_scripts/01_init_workspace.sh` | Idempotently create top-level folders and optional project folders/templates. |
| `09_scripts/40_audit_future_agent_readiness.py` | Validate future-agent readiness without launching analyses. |
| `09_scripts/33_audit_comprehensive_workspace_readiness.py` | Reviewer-facing readiness roll-up. |
| `smoke_test.sh` | Lightweight static smoke checks. |

## Samplesheets and Project Readiness

| Script | Purpose |
| --- | --- |
| `09_scripts/02_make_taxprofiler_samplesheet.py` | Generate nf-core/taxprofiler samplesheets from master metadata. |
| `09_scripts/03_make_mag_samplesheet.py` | Generate nf-core/mag samplesheets. |
| `09_scripts/04_make_funcscan_samplesheet.py` | Generate nf-core/funcscan samplesheets. |
| `09_scripts/05_project_readiness_audit.py` | Audit metadata, route decisions, database decisions, and run gates. |
| `09_scripts/23_create_project_blueprint.py` | Create project blueprint files and command stubs. |
| `09_scripts/24_audit_project_blueprint.py` | Audit project blueprint files. |

## Pipeline Wrappers

| Script | Purpose |
| --- | --- |
| `09_scripts/run_taxprofiler.sh` | Run pinned nf-core/taxprofiler with Docker. |
| `09_scripts/run_mag.sh` | Run pinned nf-core/mag with Docker. |
| `09_scripts/run_ampliseq.sh` | Run pinned nf-core/ampliseq with Docker. |
| `09_scripts/run_funcscan.sh` | Run pinned nf-core/funcscan with Docker. |

## Shared Databases

| Script | Purpose |
| --- | --- |
| `09_scripts/06_prepare_taxprofiler_database.py` | Plan/download/verify bounded taxprofiler databases. |
| `09_scripts/28_audit_shared_databases.py` | Audit shared database manifests and `/mnt/storage/db` assets. |
| `09_scripts/31_plan_shared_database_symlink_cleanup.py` | Create approval packet for symlink cleanup without deleting data. |

Before downloading or updating large shared databases, review `docs/shared_database_update_runbook.md` and the shared database manifests. Do not redownload verified staged assets by default.

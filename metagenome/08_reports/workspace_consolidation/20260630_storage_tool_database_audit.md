# Storage, Tool, and Database Audit

Generated: 2026-06-30

Historical snapshot: use `08_reports/workspace_consolidation/comprehensive_workspace_readiness.md` and refreshed component audits for current counts.

Last refreshed from component audits: `2026-06-30T22:05Z` (2026-07-01 local time).

Status: `HISTORICAL_SNAPSHOT_SUPERSEDED_BY_CURRENT_AUDITS`

## Bottom Line

This workspace is strong enough for validated bounded metagenomics pilots, and the currently tracked reusable databases now have verified storage copies under `/mnt/storage/db`. It is still not a comprehensive offline installation for every metagenomic analysis: large production databases such as GTDB-Tk, CheckM/CheckM2, BUSCO, CAT, MetaPhlAn/HUMAnN, CARD/RGI, DeepARG, antiSMASH, and other specialized functional databases remain deferred until a real project needs their biological interpretation.

Do not start broad downloads or cleanup until each database or removal action has a project reason, expected size, provenance path, and rollback plan.

## Current Storage

| Location | Current state |
| --- | --- |
| Workspace SSD root | `320G` used inside `/home/ai-pc/Work/Bioinformatics/metagenome` |
| SSD filesystem | `1.8T` total, about `546G` available during this audit |
| `/mnt/storage` | `3.6T` total, about `3.4T` available before future large downloads |
| `/mnt/storage/db` | Populated with verified shared database copies, about `28G` |

Largest workspace directories:

| Directory | Size | Interpretation |
| --- | ---: | --- |
| `07_results` | `152G` | Validation/public result artifacts, mostly MAG validation inputs and outputs |
| `work` | `137G` | Nextflow work cache; useful for resume and some scoring artifacts, not safe to prune blindly |
| `03_databases` | `28G` | Workspace database records and duplicate local copies retained pending explicit cleanup approval |
| `04_workflows` | `3.4G` | Cached nf-core assets and AMBER environments |
| `10_logs` | `191M` | Keep; low cost and high provenance value |

## Current Database State

Shared database manifest:

```text
01_metadata/_shared_databases/shared_database_relocation_manifest.tsv
```

Current audit commands:

```bash
python3 09_scripts/28_audit_shared_databases.py --json
python3 09_scripts/29_audit_work_cache_references.py --json
python3 09_scripts/30_audit_pipeline_tool_readiness.py --json
python3 09_scripts/31_plan_shared_database_symlink_cleanup.py --json
python3 09_scripts/32_audit_result_provenance_inventory.py --json
python3 09_scripts/34_audit_metadata_samplesheet_inventory.py --json
python3 09_scripts/16_mag_candidate_audit.py --json
python3 09_scripts/33_audit_comprehensive_workspace_readiness.py --json
```

Latest shared database audit status: `PASS`, with `0` errors, `0` warnings, `21` manifest records, and `2` cleanup candidates requiring explicit approval.
Latest work-cache reference audit status: `PASS`, with `0` errors, `0` warnings, `1` present durable reference, `1` verified storage-promoted source reference, `2` documented non-reusable technical cache references, `11` large real work files, and `10` cleanup review candidates requiring explicit approval.
Latest pipeline/tool readiness audit status: `PASS_WITH_LIMITATIONS`, with `0` errors, `2` warnings, `4` routes usable with limitations, `144` Docker tags inventoried, and `82` Docker-tag cleanup review candidates across `46` unique image IDs.
Latest shared database symlink cleanup plan status: `PASS`, with `2` candidates ready for explicit approval and `27.031G` of workspace database copies that can be moved to storage backup before symlink replacement. No cleanup has been executed.
Latest result/provenance inventory status: `PASS_WITH_LIMITATIONS`, with `0` errors, `3` warnings, `28` result records, `397` report files, `42` run/provenance command files, `151.429G` of `07_results` content inventoried, and `3` zero-size cleanup review candidates requiring explicit approval.
Latest metadata/samplesheet inventory status: `PASS_WITH_LIMITATIONS`, with `0` errors, `1` warning, `10` metadata contexts, `1` real project, `102` metadata files, `22` samplesheets, `338` samplesheet path references, `0` missing samplesheet path references, and `3` metadata cleanup review candidates requiring explicit approval.
Latest MAG candidate registry status: `PASS`, with `0` errors, `2` warnings for deferred large real MAG publication source URLs, and `0` runnable candidates.
Latest comprehensive workspace readiness status: `PASS_WITH_LIMITATIONS`, with `0` errors, `7` warnings, `4` of `4` routes usable with limitations, `3` verified storage databases, `18` deferred production database decisions, `1` real project readiness record, `10` metadata contexts, `22` samplesheets, `0` missing samplesheet path references, and `102` approval-gated cleanup candidates counted across review gates.

| Asset | Stable storage path | Status | Use |
| --- | --- | --- | --- |
| Kraken2/Bracken PlusPF-16 | `/mnt/storage/db/kraken2/pluspf_16_2026-02-26` | Copied and verified, about `27G`; workspace duplicate retained | Bounded first-pass shotgun taxprofiler |
| Zymo positive-control Kraken2 | `/mnt/storage/db/kraken2/zymobiomics_d6306_positive_control_v2` | Copied and verified, about `356M`; workspace duplicate retained | Zymo mock validation only, not real projects |
| AMRFinderPlus | `/mnt/storage/db/amrfinderplus/2025-07-16.1` | Promoted from volatile work cache, verified, about `237M`; workspace symlink points to storage | AMR screening when project biology justifies AMRFinderPlus |

Current helper behavior: `09_scripts/05_project_readiness_audit.py`, `09_scripts/08_prepare_paper_reproduction.py`, and `09_scripts/13_prepare_ena_shotgun_reproduction.py` prefer the storage-backed PlusPF-16 taxprofiler sheet when no project-specific database sheet exists. Historical command files and reports are left unchanged as provenance.

Not currently installed as shared production databases: GTDB-Tk, CheckM, CheckM2, BUSCO lineage sets, CAT database, large Kraken2/Bracken databases beyond PlusPF-16, MetaPhlAn/ChocoPhlAn, HUMAnN, Kaiju, Centrifuge, SILVA/UNITE/PR2/MIDORI amplicon references, CARD/RGI production database, antiSMASH/funcscan BGC databases, DeepARG, AMP databases, ABRicate auxiliary databases, or other specialized functional databases. These are now explicit deferred rows in the shared database manifest and require project-specific biological justification before download.

## Pipeline and Tool State

Cached nf-core pipeline assets exist for:

- `nf-core/taxprofiler`
- `nf-core/mag`
- `nf-core/ampliseq`
- `nf-core/funcscan`

Route readiness is currently `PASS_WITH_LIMITATIONS` for all four main routes. Each route has a wrapper, cached workflow asset, route-related Docker images, resume-backed technical validation evidence, and biological evidence reports. The limitation is important: primary validation pins are not all clean, so current runnable evidence uses compatibility validation where documented.

Runtime tools available include Nextflow, Docker, Java, Python, mamba/conda, MUMmer tools (`nucmer`, `delta-filter`, `show-coords`), the workspace-local nf-core CLI at `04_workflows/nfcore_cli_env/bin/nf-core`, and workspace-local ShellCheck at `04_workflows/static_lint_env/bin/shellcheck`. Pipeline execution still goes through the wrappers, Nextflow, Docker, and pinned route versions.

Docker has many needed containers locally, including MAG/taxprofiler/amplicon/funcscan-related images. Docker storage is significant and includes unrelated FetchM images/volumes. Do not prune Docker globally without checking unrelated projects and active containers.

## Cleanup and Migration Candidates

No deletion should happen automatically. Candidate actions need explicit approval before execution:

| Candidate | Approx. size | Proposed action | Risk |
| --- | ---: | --- | --- |
| `03_databases/kraken2/pluspf_16_2026-02-26` | `26.684G` | Approval packet generated to move workspace copy to `/mnt/storage/db/_workspace_backups/metagenome/` and replace original path with symlink to `/mnt/storage/db/kraken2/pluspf_16_2026-02-26` | Existing commands stay path-stable through symlink; execution still requires explicit approval and audit rerun |
| `03_databases/kraken2/zymobiomics_d6306_positive_control_v2` | `0.347G` | Approval packet generated to move workspace copy to `/mnt/storage/db/_workspace_backups/metagenome/` and replace original path with symlink to `/mnt/storage/db/kraken2/zymobiomics_d6306_positive_control_v2` | Mock-validation commands stay path-stable through symlink; execution still requires explicit approval and audit rerun |
| `work` cache | `136G` | Keep for now. Current audit preserves the CAMI1 read-truth BAM, marks the AMRFinderPlus work source as storage-promoted, documents two nf-core Kraken2 technical caches as non-reusable, and lists 10 large files as review-only cleanup candidates | High if deleted blindly; resume and scoring reproducibility may break |
| Docker images/volumes | large | Current audit lists 82 unrelated FetchM Docker tags across 46 unique image IDs as review-only cleanup candidates. Avoid global prune while other projects exist | High due unrelated FetchM images/volumes and active containers |
| MAG validation raw archives and FASTQs | large | Keep for now as validation provenance. Consider moving only if workspace cap becomes blocking and paths/reports are updated | Medium; validation reproducibility depends on exact paths |
| Zero-size demo/example result roots | `0G` | Current result/provenance inventory lists `_blueprint_demo`, `_intake_smoke`, and `project_a` as review-only cleanup candidates | Low disk benefit, but keep until reports and command provenance are reviewed and the user explicitly approves cleanup |

## Next Action Queue

1. Use `09_scripts/28_audit_shared_databases.py --json`, `09_scripts/29_audit_work_cache_references.py --json`, `09_scripts/30_audit_pipeline_tool_readiness.py --json`, `09_scripts/31_plan_shared_database_symlink_cleanup.py --json`, `09_scripts/32_audit_result_provenance_inventory.py --json`, `09_scripts/34_audit_metadata_samplesheet_inventory.py --json`, `09_scripts/16_mag_candidate_audit.py --json`, and `09_scripts/33_audit_comprehensive_workspace_readiness.py --json` before any database cleanup, Docker cleanup, metadata/samplesheet cleanup, result cleanup, tool install, or route-readiness claim.
2. Decide whether to run `06_runs/_workspace_consolidation/database_cleanup/shared_database_symlink_cleanup_execute.sh` after explicit approval; it is prepared but has not been run.
3. Before any `work` cleanup, run `09_scripts/29_audit_work_cache_references.py --json`, preserve `DURABLE_REFERENCE_PRESENT` paths such as the CAMI1 read-truth BAM, treat `PROMOTED_STORAGE_SOURCE_PRESENT` paths as verified-successor review items, treat `DOCUMENTED_NON_REUSABLE_WORK_SOURCE` paths as non-database preservation dependencies, and treat cleanup candidates as approval-required review items.
4. Decide production database needs from a real project blueprint rather than downloading everything: GTDB-Tk/CheckM/CheckM2/BUSCO/CAT only when MAG taxonomy or quality is needed; CARD/RGI/DeepARG/antiSMASH/HUMAnN only when the functional question requires them.
5. For comprehensive metadata analysis, create the real project blueprint first, then run readiness audit and a small taxprofiler pilot before MAG or funcscan expansion. Use a project-specific database sheet when justified; otherwise use `03_databases/taxprofiler/pluspf_16_2026-02-26_storage_databases.csv` for the starter PlusPF-16 pilot.

## Operating Rule

The workstation can run many jobs, but parallelism should follow the biological route and I/O limits: run independent audits, checks, and downloads in parallel when safe, but avoid simultaneous heavy assembly/binning jobs unless disk, RAM, Docker, and Nextflow work directories are explicitly budgeted.

# Comprehensive Metadata Analysis Goal

Status: `ACHIEVED_AS_BOUNDED_READINESS`

The long-running goal is to turn this workspace into a comprehensive, reproducible metagenomics and metadata-analysis directory without accumulating unreviewed databases, duplicated raw data, or undocumented tools.

## Current Direction

- Keep nf-core pipelines as the primary execution layer: taxprofiler, mag, ampliseq, and funcscan.
- Keep large reusable databases under `/mnt/storage/db` and reference them from workspace manifests, database sheets, or symlinks.
- Treat the SSD workspace as the active analysis area with a 500 GB safety cap, and `/mnt/storage/db` as the durable shared database volume; external capacity does not remove the biological-justification gate.
- Keep project-specific metadata, samplesheets, run commands, and reports inside the workspace.
- Do not delete validation data, work caches, Docker resources, or user files without a written candidate list and explicit approval.
- Use real project blueprints and readiness audits before launching expensive analyses.

## Scope Boundary

Comprehensive means analysis-ready and reviewer-defensible, not fully preloaded
for every possible metagenomics question. A route is complete enough for a
bounded pilot when it has a pinned nf-core wrapper, current validation evidence,
a database/tool decision record, a samplesheet/readiness path, output assertions,
run provenance, and explicit interpretation limits.

Do not add a new database, tool, helper script, or pipeline variant unless it
fills one of these gaps for a real project, a documented validation route, or a
specific reproduction claim:

- A biological question cannot be answered with the currently verified route and
  database.
- A project blueprint selects the input type, interpreted output, source,
  version/build, expected disk use, license/reuse terms, and limitation.
- A reviewer-facing report needs stronger provenance, assertion, or cleanup
  evidence than the current audits provide.

Stop adding infrastructure when the next command is already clear, the route
status and limitations are documented, and no current project or validation
claim needs the extra resource. In that situation, run or refresh the relevant
audit instead of installing another database.

## Current Evidence Snapshot

The workspace has moved from initial planning into bounded readiness with explicit gates:

- Active-goal completion evidence is recorded at `08_reports/workspace_consolidation/active_goal_completion_evidence_20260704.md`; it is the stop condition for general infrastructure build-out without a new project, validation, reproduction, or cleanup approval need.
- Shared database manifest exists at `01_metadata/_shared_databases/shared_database_relocation_manifest.tsv`.
- `/mnt/storage/db` is the preferred large-database root and currently has eight verified storage databases recorded in audits: PlusPF-16 Kraken2/Bracken, Zymo D6306 mock Kraken2, AMRFinderPlus `2025-07-16.1`, Greengenes2 DADA2 taxonomy `2024.09`, GTDB-Tk R232, CheckM2 v1.1.0, BUSCO ODB12 broad prokaryote lineages, and MetaPhlAn `mpa_vJan25_CHOCOPhlAnSGB_202503`. CheckM1 legacy compatibility data and ABRicate auxiliary candidates are linked existing local sources with extra reuse/selection gates, not fully selected default databases.
- Stable external phage-related storage roots `checkv`, `genomad`, `iphop`, `phabox`, `pharokka`, and `phold` are documented as `DOCUMENTED_EXTERNAL_DO_NOT_USE`, not promoted workspace databases; concise status is in `08_reports/workspace_consolidation/external_phage_storage_asset_status_20260704.md`, with supporting evidence in `08_reports/workspace_consolidation/external_phage_storage_asset_review_20260702.tsv`, `08_reports/workspace_consolidation/iphop_staging_audit.md`, and `01_metadata/_shared_databases/unregistered_storage_asset_review.tsv`. iPHoP now has an extracted `/current` tree with an md5 manifest, but it remains external and unselected for metagenome workspace analysis.
- `03_databases/README.md` is the compact local database index and points future agents to the storage-backed assets and deferred database gates.
- Four primary nf-core routes are usable with limitations: `taxprofiler`, `mag`, `ampliseq`, and `funcscan`.
- MAG no longer needs another default mock-validation run; CAMI2, CAMI1, and MBARC26 are completed bounded evidence with explicit limitations.
- One real project, `bmc_abx_cbm_colitis_2024`, is inventoried with blueprint audit `PASS` and readiness `PASS`. Its clean `nf-core/ampliseq 2.17.0` `run_002_qc_asv_only` completed with `--skip_taxonomy` and passed ASV/QC/provenance assertion. Historical `run_001` used default SILVA 138.2 taxonomy and is preserved only as exploratory `PASS_WITH_LIMITATIONS`. Greengenes2 DADA2 taxonomy `2024.09` is now staged and `run_003_greengenes2_taxonomy` completed as `PASS_WITH_LIMITATIONS` for modern ASV taxonomy; it is not strict manuscript-comparable legacy Greengenes OTU reproduction.
- Cleanup candidates are identified, but every cleanup class remains approval-gated. Use `docs/cleanup_approval_guide.md` before any cleanup discussion.

## Current Priorities

1. Refresh component audits before any route-readiness claim, cleanup, tool install, database download, or run launch.
2. Keep route status at `PASS_WITH_LIMITATIONS` unless the relevant component report proves a stronger claim for the exact route, version, database, and biological question.
3. Complete real-project manual gates before biological interpretation. For `bmc_abx_cbm_colitis_2024`, the amplicon reference choice is ready as Greengenes2 DADA2 taxonomy `2024.09`; use `run_003_greengenes2_taxonomy` for modern ASV taxonomy and do not use `run_001` SILVA labels for manuscript comparison.
4. Use the storage-backed PlusPF-16 sheet for first-pass shotgun pilots only when project database review says it is biologically sufficient.
5. Treat deferred database rows as intentional gates. GTDB-Tk R232, CheckM2 v1.1.0, broad BUSCO ODB12 prokaryote lineages, and linked CheckM1 are already available for selected MAG projects, but they still require project-specific selection before interpretation. HUMAnN is source-screened, not installed, and not taxprofiler-ready in the cached workflow. Do not add, update, or select CAT, SILVA, HUMAnN, CARD/RGI, antiSMASH, larger Kraken2/Bracken, Kaiju, Centrifuge, MetaPhlAn replacement indexes, or other large resources without biological need, input type, interpreted output, source URL, expected disk use, license/reuse terms, and limitation records.
6. Keep cleanup review-only unless the user explicitly approves a specific generated packet. The only currently generated cleanup execution packet is the shared database symlink cleanup plan.
7. Preserve report-referenced work artifacts before any cache cleanup, using `09_scripts/29_audit_work_cache_references.py --json` as the gate. Verified storage-promoted work sources and documented non-reusable technical sources are not preservation requirements by themselves, but deletion still needs explicit approval.
8. Preserve result/report/run provenance before any cleanup under `07_results`, `08_reports`, or `06_runs`, using `09_scripts/32_audit_result_provenance_inventory.py --json` as the gate.
9. Preserve metadata, raw-root, and samplesheet provenance before cleanup or interpretation using `09_scripts/34_audit_metadata_samplesheet_inventory.py --json` as the gate.
10. Use `docs/manuscript_reporting_checklist.md` before manuscript-style claims, publication-ready summaries, or downstream methods text; every interpreted result should have traceable metadata, command, workflow, database, QC, and limitation evidence.
11. Start any new real project through `09_scripts/23_create_project_blueprint.py`, `09_scripts/24_audit_project_blueprint.py`, and `09_scripts/05_project_readiness_audit.py`.


## Future AI Operating Guidelines

Start every continuation from current evidence, not memory. For cleanup, storage, route-readiness, database, or comprehensive-workspace decisions, run the full non-destructive refresh bundle first, then run the system check when local runtime state matters:

```bash
bash 09_scripts/35_refresh_workspace_state.sh
bash 09_scripts/00_check_system.sh
```

If you need to debug one component manually, run the complete source-audit set before relying on the roll-up or cleanup packet:

```bash
python3 09_scripts/28_audit_shared_databases.py --json
python3 09_scripts/36_audit_iphop_staging.py --json
python3 09_scripts/29_audit_work_cache_references.py --json
python3 09_scripts/30_audit_pipeline_tool_readiness.py --json
python3 09_scripts/31_plan_shared_database_symlink_cleanup.py --json
python3 09_scripts/34_audit_metadata_samplesheet_inventory.py --json
python3 09_scripts/16_mag_candidate_audit.py --json
python3 09_scripts/07_paper_reproduction_audit.py --json
python3 09_scripts/11_publication_reproduction_registry.py --json
python3 09_scripts/37_write_external_phage_storage_status.py --json
python3 09_scripts/32_audit_result_provenance_inventory.py --json
python3 09_scripts/33_audit_comprehensive_workspace_readiness.py --json
```

Use these files as the source of truth:

```text
01_metadata/_shared_databases/shared_database_relocation_manifest.tsv
01_metadata/_shared_databases/unregistered_storage_asset_review.tsv
08_reports/workspace_consolidation/shared_database_audit.md
08_reports/workspace_consolidation/external_phage_storage_asset_status_20260704.md
08_reports/workspace_consolidation/external_phage_storage_asset_review_20260702.tsv
08_reports/workspace_consolidation/humann_source_size_screen_20260704.md
08_reports/workspace_consolidation/work_cache_reference_audit.md
08_reports/workspace_consolidation/work_cache_reference_audit_cleanup_candidates.tsv
08_reports/workspace_consolidation/pipeline_tool_readiness_audit.md
08_reports/workspace_consolidation/pipeline_tool_readiness_routes.tsv
08_reports/workspace_consolidation/pipeline_tool_readiness_cleanup_candidates.tsv
08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.md
08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.tsv
08_reports/workspace_consolidation/result_provenance_inventory.md
08_reports/workspace_consolidation/result_provenance_inventory_result_records.tsv
08_reports/workspace_consolidation/result_provenance_inventory_cleanup_candidates.tsv
08_reports/workspace_consolidation/metadata_samplesheet_inventory.md
08_reports/workspace_consolidation/metadata_samplesheet_inventory_projects.tsv
03_databases/README.md
docs/analysis_routes.md
docs/cleanup_approval_guide.md
docs/manuscript_reporting_checklist.md
08_reports/workspace_consolidation/cleanup_review_packet.md
08_reports/workspace_consolidation/comprehensive_workspace_readiness_cleanup_candidates.tsv
08_reports/workspace_consolidation/metadata_samplesheet_inventory_samplesheets.tsv
08_reports/workspace_consolidation/comprehensive_workspace_readiness.md
08_reports/workspace_consolidation/comprehensive_workspace_readiness_next_actions.tsv
08_reports/workspace_consolidation/active_goal_completion_evidence_20260704.md
08_reports/workspace_consolidation/20260630_database_relocation_plan.md (historical context only; use current database audits for counts)
08_reports/workspace_consolidation/20260630_storage_tool_database_audit.md (historical context only; use current audits for counts)
01_metadata/bmc_abx_cbm_colitis_2024/amplicon_reference_decision.md
06_runs/bmc_abx_cbm_colitis_2024/ampliseq/run_003_greengenes2_taxonomy_candidate_command.sh
08_reports/project_readiness/bmc_abx_cbm_colitis_2024/run_002_qc_asv_only_output_assertion.md
08_reports/project_readiness/bmc_abx_cbm_colitis_2024/run_003_greengenes2_taxonomy_output_assertion.md
06_runs/bmc_abx_cbm_colitis_2024/project_run_manifest.tsv
```

Decision rules:

- Move databases to `/mnt/storage/db` only with versioned paths, provenance, and verification.
- Treat deferred rows in `shared_database_relocation_manifest.tsv` as decision gates: do not download them until source URL, size, license/reuse, input, interpreted output, and biological need are filled for the specific project.
- For taxprofiler starter runs, prefer project-specific sheets; otherwise use the audited storage-backed PlusPF sheet `03_databases/taxprofiler/pluspf_16_2026-02-26_storage_databases.csv` when present. Keep the legacy workspace sheet only as fallback or historical provenance.
- Keep lightweight sheets and symlinks under `03_databases/` when they make nf-core commands easier to run.
- Do not delete duplicate database copies until the storage copy is verified, command sheets are updated or symlinks are in place, and the user has explicitly approved cleanup.
- Use `cleanup_review_packet.md` as the cleanup triage overview, `comprehensive_workspace_readiness_cleanup_candidates.tsv` as the consolidated machine-readable candidate list, and `shared_database_symlink_cleanup_plan.md` as the database-copy cleanup approval packet; executing its generated command moves copies to a storage backup and creates symlinks, but execution still requires explicit user approval. Reviewer-facing cleanup packets and comprehensive roll-up outputs are excluded from work-cache durable-reference scanning, so review paths listed there are not preservation evidence by themselves.
- Treat symlinks into `work/` as unstable; promote or redownload those databases before production runs.
- Treat `work_cache_reference_audit_cleanup_candidates.tsv` as a review list only. Do not remove any listed file until related run outputs, resume needs, durable references, storage-promoted sources, and documented non-reusable technical sources have been checked and the user explicitly approves deletion.
- Treat route readiness as `PASS_WITH_LIMITATIONS` until primary validation pins, compatibility pins, biological evidence, and project-specific databases have all been checked in `pipeline_tool_readiness_audit.md`.
- Treat `pipeline_tool_readiness_cleanup_candidates.tsv` as a Docker review list only; many tags share image IDs and may belong to unrelated FetchM work.
- Treat `result_provenance_inventory_cleanup_candidates.tsv` as a review list only. Do not remove even zero-size demo/example result roots until reports, command stubs, and future reproducibility value have been checked and the user explicitly approves cleanup.
- Treat `metadata_samplesheet_inventory.md` as the global gate for metadata/raw/samplesheet state. If a real-project readiness audit reports `WARN`, treat it as a manual gate, and fix or document missing samplesheet path references before running that samplesheet.
- Treat `comprehensive_workspace_readiness.md` as the roll-up, not as a replacement for component evidence. If it says `PASS_WITH_LIMITATIONS`, inspect the listed component reports before making claims or launching work.
- Use parallelism for independent audits, checks, and downloads, but avoid overlapping heavy assembly/binning jobs unless disk, RAM, and I/O budgets are documented.
- When a long download or run is required, document the command and expected output first, start it only when biologically justified, and poll sparingly instead of burning tokens.
- For real projects, start from blueprint and readiness audits; do not jump directly to MAG or funcscan before taxonomic/sample QC justifies it.

## Review Standard

A route is considered ready only when inputs, database choice, commands, outputs, provenance, limitations, and report interpretation are documented. Technical success alone is not biological success.

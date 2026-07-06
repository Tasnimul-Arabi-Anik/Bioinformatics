# Shared Database Relocation Plan

Generated: 2026-06-30

Status: `PLAN_READY_NO_DATABASES_MOVED`

Manifest: `01_metadata/_shared_databases/shared_database_relocation_manifest.tsv`

## Decision

Use `/mnt/storage/db` as the durable root for large reusable databases, while keeping lightweight database sheets, symlinks, and provenance records inside this workspace. Do not download all databases up front. Install or move databases only when a route or real project needs their biological interpretation.

## First Safe Move Candidate

The first controlled relocation candidate is Kraken2/Bracken PlusPF-16:

- Current path: `03_databases/kraken2/pluspf_16_2026-02-26`
- Target path: `/mnt/storage/db/kraken2/pluspf_16_2026-02-26`
- Current size: about `27G`
- Verification: `03_databases/kraken2/pluspf_16_2026-02-26/provenance/verification.json` reports `PASS`
- Legacy database sheet points to the workspace path: `03_databases/taxprofiler/pluspf_16_2026-02-26_databases.csv`
- Storage-backed database sheet points to `/mnt/storage/db`: `03_databases/taxprofiler/pluspf_16_2026-02-26_storage_databases.csv`

Proposed execution, after approval: copy or move to the target path, verify checksums, then either replace the workspace database directory with a symlink or write a new database sheet pointing to `/mnt/storage/db`. Do not leave both full copies long term.

## Unsafe Current Database Link

`03_databases/amrfinderplus/2025-07-16.1` is a symlink into `work/99/.../amrfinderdb/2025-07-16.1`. Treat this as unstable. Before production funcscan, promote a verified AMRFinderPlus database into `/mnt/storage/db/amrfinderplus/2025-07-16.1` or redownload it with provenance.

## Deferred Large Databases

GTDB-Tk, CheckM/CheckM2, BUSCO, CAT, larger taxonomic databases, and specialized functional databases are not installed. Keep them deferred until a project explicitly needs taxonomy, MAG quality estimates, lineage completeness, contig/bin taxonomy, ARG/BGC/AMP screening, or another defined output.

## Approval Gate

Before moving, copying, deleting, or downloading any database, record:

- Biological question answered
- Input type and pipeline route
- Interpreted output
- Database version/build/date
- Source URL/license or reuse status
- Expected size and target path
- Checksum or verification method
- Known interpretation limitation

## PlusPF-16 Storage Copy Result

The PlusPF-16 database has been copied non-destructively to `/mnt/storage/db/kraken2/pluspf_16_2026-02-26` and verified against the existing MD5 checksums.

- Verification report: `08_reports/workspace_consolidation/20260630_pluspf16_storage_copy_verification.json`
- Storage-backed taxprofiler sheet: `03_databases/taxprofiler/pluspf_16_2026-02-26_storage_databases.csv`
- Workspace copy retained: `03_databases/kraken2/pluspf_16_2026-02-26`

Current helper behavior: new project readiness and bounded shotgun-reproduction commands prefer the storage-backed sheet when no project-specific sheet exists.

Next cleanup decision: after confirming historical commands either remain intentionally path-stable or use a symlink, remove the duplicate workspace copy only with explicit approval.

## AMRFinderPlus Storage Promotion Result

The AMRFinderPlus database version `2025-07-16.1` has been promoted out of the volatile Nextflow work cache into `/mnt/storage/db/amrfinderplus/2025-07-16.1`.

- Verification report: `08_reports/workspace_consolidation/20260630_amrfinderplus_storage_copy_verification.json`
- Files verified by SHA256: `161`
- Workspace symlink now resolves to: `/mnt/storage/db/amrfinderplus/2025-07-16.1`

Use this only when a project has a documented AMR screening question. This does not replace CARD/RGI, DeepARG, BGC, AMP, or other functional databases if those are the selected biological questions.

## Zymo Mock-Control Database Storage Copy Result

The ZymoBIOMICS D6306 positive-control Kraken2 database has been copied non-destructively to `/mnt/storage/db/kraken2/zymobiomics_d6306_positive_control_v2` and verified by SHA256 comparison.

- Verification report: `08_reports/workspace_consolidation/20260630_zymo_storage_copy_verification.json`
- Files verified by SHA256: `44`
- Workspace copy retained: `03_databases/kraken2/zymobiomics_d6306_positive_control_v2`

Use this database only for the Zymo mock-control validation context. It is not a real-project or environmental-sample classifier.

## Symlink Cleanup Approval Packet

A non-destructive cleanup approval packet has been generated for the two verified duplicate workspace database copies. No cleanup has been executed.

- Planner: `09_scripts/31_plan_shared_database_symlink_cleanup.py --json`
- Plan report: `08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.md`
- Ready candidates: `2`
- Workspace copy size that can be moved off SSD after explicit approval: `27.031G`
- Generated execute script: `06_runs/_workspace_consolidation/database_cleanup/shared_database_symlink_cleanup_execute.sh`
- Generated rollback script: `06_runs/_workspace_consolidation/database_cleanup/shared_database_symlink_cleanup_rollback.sh`

The execute script is approval-gated with `METAGENOME_APPROVED_DB_SYMLINK_CLEANUP=yes`. It moves each workspace copy into `/mnt/storage/db/_workspace_backups/metagenome/<timestamp>/` before creating a symlink at the original workspace path, then requires rerunning the shared database audit. Do not run it without explicit user approval.

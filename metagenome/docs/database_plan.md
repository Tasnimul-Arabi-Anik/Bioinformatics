# Database Plan

Databases are shared across projects and should be treated as versioned analysis inputs.

Do not download every possible database up front. Add databases only when they support a defined biological question and when their taxonomy, marker coverage, or functional scope matches the samples.

## Directory Pattern

Use versioned folders and never overwrite a database version:

```text
03_databases/
  kraken2/
    standard_2026-06-01/
  bracken/
    standard_2026-06-01_readlen150/
  metaphlan/
    metaphlan_2026-06/
  kaiju/
    nr_2026-06-01/
  centrifuge/
    nt_2026-06-01/
  funcscan/
    arg/
    bgc/
    amp/
```

Avoid ambiguous names such as `latest` for manuscript analyses. If you use a convenience symlink named `current`, document the real target folder in the project methods.

Large reusable databases should preferentially live under the external storage root:

```text
/mnt/storage/db
```

## Storage Topology

Treat the SSD workspace and `/mnt/storage/db` as two different resources:

- The workspace SSD holds active project metadata, samplesheets, run commands, logs, results, workflow caches, and `work/`. The 500 GB workspace cap remains the active-analysis safety gate even when external storage has free space.
- `/mnt/storage/db` holds durable, versioned, reusable database assets and the approval-gated database backup area `/mnt/storage/db/_workspace_backups/metagenome/`. More space there makes justified database staging easier; it is not permission to download every database.
- `03_databases/` holds lightweight database sheets, provenance notes, and stable symlinks or compatibility pointers back to `/mnt/storage/db`.
- Pipeline outputs should stay under the workspace project layout unless the user explicitly approves a different result-storage plan and the provenance records the external path.

Keep lightweight workspace records, database sheets, or symlinks under `03_databases/` when that improves provenance or pipeline compatibility. Do not duplicate large database folders into the workspace unless a specific pipeline requires local paths and the disk impact is documented.


## Current Shared Database Relocation Manifest

Use this manifest and the refreshed audit reports before moving existing databases or downloading new shared databases:

```text
01_metadata/_shared_databases/shared_database_relocation_manifest.tsv
08_reports/workspace_consolidation/shared_database_audit.md
08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.md
08_reports/workspace_consolidation/comprehensive_workspace_readiness.md
```

The dated relocation plan `08_reports/workspace_consolidation/20260630_database_relocation_plan.md` is historical context only; use the current audits above for counts and cleanup state.

Current policy decision: `/mnt/storage/db` is the durable root for large reusable databases, while lightweight database sheets, symlinks, and provenance notes may remain in `03_databases/`. The shared manifest now records verified storage databases plus explicit deferred decisions for MAG taxonomy/QC, larger shotgun taxonomic profilers, marker-reference databases, read-level functional profiling, and specialized funcscan resources. Deferred rows are intentional gates, not missing installs: each requires a project biological question, input type, interpreted output, expected disk impact, source URL, license/reuse review, and known limitation before download. Source-candidate screening for the deferred rows is recorded in `08_reports/workspace_consolidation/deferred_database_source_candidates_20260701.md`; use it as planning provenance, not as approval to download.

The current verified storage layer includes PlusPF-16 Kraken2/Bracken, the Zymo D6306 mock-only Kraken2 database, AMRFinderPlus `2025-07-16.1`, Greengenes2 DADA2 taxonomy `2024.09`, GTDB-Tk R232, CheckM2 v1.1.0, broad BUSCO ODB12 bacteria/archaea lineages, and MetaPhlAn `mpa_vJan25_CHOCOPhlAnSGB_202503`. CheckM1 legacy data and ABRicate auxiliary databases are linked as existing-source review-gated records, not broad ready-to-interpret resources. Future agents should check for updates and stage new versioned directories only when justified; use `docs/shared_database_update_runbook.md` before changing any database symlink, manifest row, or project database decision.

Audit current shared database state with:

```bash
python3 09_scripts/28_audit_shared_databases.py --json
```

Unregistered directories under `/mnt/storage/db` are tracked separately in:

```text
01_metadata/_shared_databases/unregistered_storage_asset_review.tsv
08_reports/workspace_consolidation/shared_database_unregistered_storage_assets.tsv
08_reports/workspace_consolidation/external_phage_storage_asset_status_20260704.md
```

The review queue is only a triage record. A row there does not make an asset usable, verified, or safe to delete. Before any unregistered storage root is used or promoted, record the owner/source, biological question, input, interpreted output, version/build, source URL, checksum or manifest, license/reuse terms, expected disk use, and limitation. Promote it to `shared_database_relocation_manifest.tsv` only when a project, validation route, or reproduction claim needs it. Leave it as `REVIEW_REQUIRED` or `DOCUMENTED_EXTERNAL_DO_NOT_USE` when it is external, incomplete, or not selected for the workspace. The current phage-related external roots are summarized in `08_reports/workspace_consolidation/external_phage_storage_asset_status_20260704.md`.

When verified duplicate workspace copies exist, refresh the approval packet before any cleanup:

```bash
python3 09_scripts/31_plan_shared_database_symlink_cleanup.py --json
```

This planner does not move or delete data. Its generated execute script is approval-gated and moves duplicate workspace copies into `/mnt/storage/db/_workspace_backups/metagenome/` before creating symlinks at the original workspace paths. Run it only after explicit user approval, then rerun the shared database audit, symlink cleanup plan, pipeline/tool readiness audit, and comprehensive readiness roll-up.

## Recommended Database Types

Use the shared manifest first to see whether a database is verified, deferred, or cleanup-gated. Add a new manifest row before staging any production database that is not already listed.

For `nf-core/taxprofiler`:

- Kraken2 database
- Bracken database built for the expected read length
- MetaPhlAn database; Jan 2025 is staged at `/mnt/storage/db/metaphlan/mpa_vJan25_CHOCOPhlAnSGB_202503/current` and has a dedicated storage sheet under `03_databases/taxprofiler/`, but project database decisions still choose whether to use it.
- Kaiju database
- Centrifuge database, if available

For `nf-core/mag`:

- Use the staged `/mnt/storage/db` MAG database layer when a project blueprint selects it: GTDB-Tk R232 for taxonomy/placement, CheckM2 v1.1.0 or linked CheckM1 for completeness/contamination, and BUSCO ODB12 bacteria/archaea for marker completeness support.
- Let the pipeline manage smaller required databases during testing.
- For repeated work, cache larger databases under `/mnt/storage/db` and document the parameters used in the shared manifest or the project database manifest. `03_databases/external_database_inventory.tsv` may retain helper-script or historical inventory rows, but it is not a replacement for the shared manifest.

For `nf-core/ampliseq`:

- SILVA, Greengenes, UNITE, PR2, MIDORI, or another marker-appropriate reference.
- Store custom classifier files with version and source notes.

For `nf-core/funcscan`:

- AMR/ARG databases
- BGC databases
- AMP databases
- Any custom HMM sets used for screening

## Disk Budget

The current workspace cap is 500 GB. Large databases can consume most of that budget. Add only the databases needed for the current project and prefer shared versioned copies over duplicate downloads. External database storage under `/mnt/storage/db` reduces pressure on the workspace, but it does not remove the need to document the biological question, input, interpreted output, database version, expected size, source URL, license/reuse status, and known limitation before downloading a large database. The manifest columns `input_required`, `expected_disk_gb`, `source_url`, and `license_or_reuse` are part of that gate.


## Starter Shotgun Database

For first-pass shotgun taxonomic profiling, the workspace can prepare Ben Langmead's Kraken2/Bracken PlusPF-16 database from the 2026-02-26 build. This is a bounded broad database, not a production-scale all-purpose database. Use it when the biological question is exploratory taxonomic profiling and the project does not yet justify a larger or more specialized database.

Plan the download before fetching anything:

```bash
python3 09_scripts/06_prepare_taxprofiler_database.py --plan
```

If the plan stays under the 500 GB workspace cap, prepare the database and shared nf-core/taxprofiler database sheet:

```bash
python3 09_scripts/06_prepare_taxprofiler_database.py \
  --download pluspf-16 \
  --verify \
  --extract \
  --write-sheet
```

This creates a workspace database copy and legacy workspace sheet:

```text
03_databases/kraken2/pluspf_16_2026-02-26/
03_databases/taxprofiler/pluspf_16_2026-02-26_databases.csv
```

When the verified storage copy exists, use this storage-backed sheet for new first-pass taxprofiler commands instead of duplicating the database in the workspace:

```text
03_databases/taxprofiler/pluspf_16_2026-02-26_storage_databases.csv
```

Both shared sheets enable Kraken2 and Bracken with 150 bp species-level Bracken output. Write a project-specific database sheet instead when reads have a different length, the samples need a specialized reference, or manuscript interpretation requires a larger database.

## Manuscript Documentation

For each database, record:

- Database name
- Version or build date
- Download URL or source
- Build command, if locally built
- Read length used for Bracken, if relevant
- File path used in the run
- Date downloaded or generated
- Checksum, if available

Place project-specific notes under:

```text
06_runs/<project>/<pipeline>/<run_id>/
```


## Existing System Databases and Caches

If a large database or stable cache already exists elsewhere on the workstation, do not copy it by default. Prefer one of these approaches:

- Point a pipeline database sheet or parameter directly at the existing path.
- Create a clearly named symlink under `03_databases/<database>/<version>/` when the pipeline expects a path inside the workspace.
- Store a small provenance note beside the symlink with real target path, version, source, build date, checksum if available, and date linked.

Do not symlink volatile temporary work directories as databases. Do not link host-installed executables into nf-core runs unless the pipeline documents support for external binaries; Docker containers remain the preferred tool runtime.

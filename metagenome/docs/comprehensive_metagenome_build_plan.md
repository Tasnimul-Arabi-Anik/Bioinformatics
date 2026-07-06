# Comprehensive Metagenome Build Plan

This workspace is being built for broad metagenomic analysis readiness.

nf-core pipelines and their Docker containers are the primary tool layer. Do not
install standalone copies of tools already covered by `nf-core/taxprofiler`,
`nf-core/mag`, `nf-core/ampliseq`, or `nf-core/funcscan` unless a database
builder, validator, or non-pipeline command specifically requires a host tool.

For the current consolidated setup map, read `docs/future_agent_quickstart.md`
and the matrices under `01_metadata/_workspace_capabilities/` before adding
tools or databases.

Pipeline assets and small helper environments should stay in this workspace,
mainly under `04_workflows/`. Large databases should stay under
`/mnt/storage/db/` and be referenced from workspace manifests, samplesheets, or
project blueprints.

## Storage Policy

- Pipeline assets, workflow caches, and small helper environments: `04_workflows/`
- Database roots: `/mnt/storage/db/`
- Install logs and command records: `10_logs/` and `06_runs/`
- Database decision/provenance records: `01_metadata/_shared_databases/`

Do not duplicate large database payloads inside the workspace.
Do not duplicate pipeline-provided tools as host installs by default.

## Install Tiers

Tier 1 covers the most reusable databases for real metagenome projects:

- MAG taxonomy and quality: GTDB-Tk, CheckM2, BUSCO bacterial/archaeal lineages
- Shotgun taxonomy beyond Kraken2 PlusPF-16: MetaPhlAn, Kaiju, Centrifuge, larger Kraken2/Bracken indexes
- Read-level functional profiling: HUMAnN, only after a separate runtime and database-generation decision
- Functional screening beyond AMRFinderPlus: CARD/RGI, ABRicate auxiliary DBs, antiSMASH
- Amplicon references: SILVA, UNITE, PR2, MIDORI

Tier 2 covers heavier or more specialized assets:

- CAT/BAT large protein taxonomy databases
- Larger Kraken2/Bracken indexes such as PlusPF/full/core_nt/GTDB
- DeepARG model/database bundles
- AMP-specific resources

Tier 3 covers project-specific expansions:

- Custom Kraken2/Centrifuge databases
- Marker-specific trained classifiers
- Extra BUSCO lineages
- Manuscript-specific author databases

## Practical Rule

Build the shared core database layer here, but keep every install traceable:
record source URL, version/build, checksum when available, disk impact, reuse
terms, biological use, and limitations before calling a resource ready. Future
agents should update this layer by checking upstream releases and staging new
versioned directories, not by rebuilding or overwriting existing versions.

If a pipeline container already supplies the executable, prefer installing only
the database and documenting the exact pipeline parameter or environment variable
that points to `/mnt/storage/db`.

Current verified storage layer: PlusPF-16 Kraken2/Bracken, the Zymo D6306
mock-only Kraken2 database, AMRFinderPlus `2025-07-16.1`, Greengenes2 DADA2
`2024.09`, GTDB-Tk R232, CheckM2 v1.1.0, BUSCO ODB12 bacteria/archaea broad
lineages, and MetaPhlAn `mpa_vJan25_CHOCOPhlAnSGB_202503` are verified under
`/mnt/storage/db`. CheckM1 legacy data and ABRicate auxiliary databases are
linked as existing-source review-gated records, not broad ready-to-interpret
resources. These assets are available for selected projects, but they are not
automatically selected for every run.

HUMAnN is source-screened but not installed, and the cached operational
`nf-core/taxprofiler` 2.0.0 route has no HUMAnN module. External phage-related
storage roots such as CheckV, geNomad, iPHoP, PhaBOX, Pharokka, and Phold are
known external assets, not promoted metagenome-workspace databases. Use
`docs/shared_database_update_runbook.md`,
`08_reports/workspace_consolidation/humann_source_size_screen_20260704.md`, and
`08_reports/workspace_consolidation/external_phage_storage_asset_status_20260704.md`
before checking for updates, staging another version, or touching those roots.


Before starting a large download or update, check the update runbook, reuse scan, and manifests:

- `docs/shared_database_update_runbook.md`
- `08_reports/workspace_consolidation/existing_database_reuse_scan_20260703.md`
- `08_reports/workspace_consolidation/existing_database_reuse_scan_20260703.tsv`
- `01_metadata/_shared_databases/comprehensive_database_install_queue.tsv`

Confirmed reusable local candidates should be referenced from `/mnt/storage/db`
by symlink/provenance first. Do not copy or re-download CheckM1 or ABRicate
auxiliary databases unless a project explicitly requires a physical copy.

# Databases

This directory is for lightweight database records, nf-core database sheets, and
stable symlinks. Large reusable databases should live under the shared storage
root:

```text
/mnt/storage/db
```

Do not download every possible database up front. Add or install a database only
when a project or validation route records the biological question, required
input, interpreted output, version/build, expected disk use, source URL,
license/reuse terms, checksum when available, and interpretation limitation.
The external storage volume provides capacity for justified shared databases; it
does not change the 500 GB active-workspace safety gate for runs and `work/`.

## Authoritative Records

Use these current manifests and reports before adding, moving, or deleting database assets:

```text
01_metadata/_shared_databases/shared_database_relocation_manifest.tsv
01_metadata/_shared_databases/unregistered_storage_asset_review.tsv
08_reports/workspace_consolidation/shared_database_audit.md
08_reports/workspace_consolidation/external_phage_storage_asset_review_20260702.tsv
08_reports/workspace_consolidation/external_phage_storage_asset_status_20260704.md
08_reports/workspace_consolidation/iphop_staging_audit.md
08_reports/workspace_consolidation/humann_source_size_screen_20260704.md
08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.md
docs/shared_database_update_runbook.md
```

`03_databases/external_database_inventory.tsv` is a helper and historical
inventory used by preparation/audit scripts, not the current source of truth for
shared database readiness. Use the shared manifest and current audit reports for
current counts, statuses, and cleanup decisions.

Refresh the current state with:

```bash
python3 09_scripts/28_audit_shared_databases.py --json
python3 09_scripts/31_plan_shared_database_symlink_cleanup.py --json
```

## Current Storage Assets

| Asset | Route | Storage path | Workspace pointer | Source/provenance | Use |
| --- | --- | --- | --- | --- | --- |
| PlusPF-16 Kraken2/Bracken `2026-02-26` | `taxprofiler` | `/mnt/storage/db/kraken2/pluspf_16_2026-02-26` | `03_databases/taxprofiler/pluspf_16_2026-02-26_storage_databases.csv`; `03_databases/kraken2/pluspf_16_2026-02-26` symlink | Ben Langmead index page and S3 archive URL are recorded in the shared manifest; download manifest and MD5 verification are retained. | First-pass shotgun Kraken2/Bracken profiling when project database review says PlusPF-16 is sufficient. |
| MetaPhlAn `mpa_vJan25_CHOCOPhlAnSGB_202503` | `taxprofiler` | `/mnt/storage/db/metaphlan/mpa_vJan25_CHOCOPhlAnSGB_202503/current` | `03_databases/taxprofiler/metaphlan_mpa_vJan25_CHOCOPhlAnSGB_202503_storage_databases.csv` | Segata/biobakery source archive and official Bowtie2 index archive md5s are recorded; completion marker and build log are retained. | Marker-based species/SGB profiling when project database review selects MetaPhlAn; not a default replacement for Kraken2/Bracken and not biological validation by itself. |
| ZymoBIOMICS D6306 positive-control Kraken2 database | `mock_validation` | `/mnt/storage/db/kraken2/zymobiomics_d6306_positive_control_v2` | `03_databases/kraken2/zymobiomics_d6306_positive_control_v2` symlink | Local source bundle and SHA256 are recorded; original remote URL is not locally recorded, so vendor terms must be checked before reuse outside workspace validation. | Positive-control mock validation only; never use for real environmental samples. |
| AMRFinderPlus `2025-07-16.1` | `funcscan` | `/mnt/storage/db/amrfinderplus/2025-07-16.1` | `03_databases/amrfinderplus/2025-07-16.1` symlink | NCBI AMRFinderPlus source page, local `version.txt`, `database_format_version.txt`, `changes.txt`, and SHA256 storage verification are recorded. | AMRFinderPlus-enabled funcscan only when a project asks an AMR question. |
| Greengenes2 DADA2 taxonomy `2024.09` | `ampliseq` | `/mnt/storage/db/ampliseq/greengenes2_2024_09_dada2` | no workspace copy | Zenodo file URL, MD5, CC-BY-4.0 reuse note, and storage verification are recorded. | BMC mouse fecal 16S V3-V4 modern ASV taxonomy through `nf-core/ampliseq 2.17.0`; not strict manuscript-comparable legacy Greengenes OTU reproduction. |
| GTDB-Tk R232 | `mag` | `/mnt/storage/db/gtdbtk/r232/current` | no workspace copy | Official GTDB-Tk package URL, observed MD5, archive bytes, extraction path, and completion marker are recorded. | MAG/genome taxonomy and placement only when selected by project blueprint or validation plan; not completeness or contamination QC. |
| CheckM2 database `v1.1.0` | `mag` | `/mnt/storage/db/checkm2/v1.1.0/current` and `/mnt/storage/db/checkm2/v1.1.0/current_dmnd` | no workspace copy | Zenodo source URL, observed MD5, DIAMOND database marker, and completion marker are recorded. | Modern MAG completeness/contamination estimates when selected; not taxonomy and not truth-set scoring. |
| BUSCO ODB12 bacteria/archaea broad lineages `2026-05-22` | `mag` | `/mnt/storage/db/busco/odb12_2026_05_22/current` | no workspace copy | BUSCO `file_versions.tsv`, lineage URLs, MD5 values, and completion marker are recorded. | Broad prokaryotic BUSCO completeness support when selected; prefer narrower lineages after taxonomy is known. |
| CheckM1 legacy `2015-01-16` | `mag` | `/mnt/storage/db/checkm/2015_01_16/current` | symlink to existing `/home/ai-pc/checkm_database` source | Existing local source provenance and checksums are recorded; upstream terms still need review for publication reuse. | Compatibility only when a project or reproduction target explicitly selects CheckM1. |

The PlusPF-16 and Zymo workspace database payloads were moved to the storage
backup root `/mnt/storage/db/_workspace_backups/metagenome/20260704T131128Z/`
on 2026-07-04 after explicit approval, and their original workspace paths now
resolve through stable symlinks to `/mnt/storage/db`. Keep the rollback backup
unless a later cleanup packet explicitly approves removing it.

## External Non-Selected Storage Roots

The shared storage root also contains phage-related database trees created by
external PhageFlow/Pharokka work. `checkv`, `genomad`, `phabox`, `pharokka`,
and `phold` are documented in
`08_reports/workspace_consolidation/external_phage_storage_asset_review_20260702.tsv`
as `DOCUMENTED_EXTERNAL_DO_NOT_USE`. They are not promoted metagenome workspace
databases and should not be used, cleaned, or cited as verified route inputs
unless a future project or validation plan promotes them through the shared
database manifest.

`/mnt/storage/db/iphop` now has an extracted `/current` tree and an extracted
`md5checkfile.txt`, but it is still documented as external/non-selected for this
metagenome workspace. Use `01_metadata/_shared_databases/unregistered_storage_asset_review.tsv`
and `08_reports/workspace_consolidation/iphop_staging_audit.md` for the current
iPHoP state. Do not use, clean up, or promote iPHoP unless a project blueprint or
validation plan selects a phage host-prediction route and records source, reuse,
checksum, biological need, and limitations.

## Deferred Databases

Deferred rows in the shared manifest are intentional decision gates, not missing
installs. GTDB-Tk R232, CheckM2 v1.1.0, broad BUSCO ODB12 lineages, and linked
CheckM1 are already available for selected MAG work, but they are not
automatically selected for interpretation. MetaPhlAn Jan 2025 is staged for selected taxprofiler projects, but it is not a default classifier. HUMAnN is source-screened, not installed, and not supported by the cached `nf-core/taxprofiler` 2.0.0 route without a separate runtime/pipeline decision. Do not add, update, or select CAT,
larger Kraken2, HUMAnN, Kaiju, Centrifuge, SILVA, UNITE, PR2,
MIDORI, CARD/RGI, DeepARG, antiSMASH, AMP databases, ABRicate auxiliary
databases, or new versions of existing databases until a project-specific
manifest records why that database is biologically needed.

## Path Rules

For large databases that already exist elsewhere on the workstation, or new
large databases staged under `/mnt/storage/db`, prefer one of these:

- Point the nf-core database sheet directly to the stable storage path.
- Add a clearly named symlink under `03_databases/` only when keeping a workspace
  path improves provenance or pipeline compatibility.
- Keep small database sheets and provenance notes in this workspace.

Do not copy large databases just to make paths look tidy. Do not link transient
Nextflow `work/` directories as databases. Do not delete or replace database
copies without a generated candidate list and explicit user approval.

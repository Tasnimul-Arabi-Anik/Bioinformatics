# Shared Database Audit

Status: `PASS_WITH_LIMITATIONS`

Generated: `2026-07-06T12:19:10+00:00`

## Summary

- Manifest rows: `28`
- Database sheets audited: `3`
- Sheet rows audited: `5`
- Source provenance classes: `{'DEFERRED_SOURCE_CANDIDATE_RECORDED': 16, 'DEFERRED_SOURCE_NOTE_RECORDED': 1, 'LOCAL_SOURCE_BUNDLE_ONLY': 1, 'REMOTE_SOURCE_RECORDED': 8, 'SOURCE_NOTE_RECORDED': 2}`
- Reuse/terms classes: `{'LICENSE_RECORDED': 1, 'REUSE_REVIEW_REQUIRED': 27}`
- Unregistered storage assets: `6` / `318.659` GB
- Recently modified unregistered storage assets: `0` within `60.0` minutes
- Active storage-referencing processes: `0` total; `0` unregistered assets affected
- Unregistered storage review queue: `6` records; `0` open gates; `0` missing review records
- Errors: `0`
- Warnings: `1`
- Cleanup candidates: `0`

## Source Provenance Classes

These classes make the source/reuse state scannable without changing pass/fail status. `REMOTE_SOURCE_RECORDED` means an installed database has an explicit remote source URL; `LOCAL_SOURCE_BUNDLE_ONLY` means a local bundle is preserved but the original remote URL is not recorded; `DEFERRED_SOURCE_GATE` marks intentional not-installed decisions that still need source review before download; `DEFERRED_SOURCE_CANDIDATE_RECORDED` means an official planning source has been recorded, but exact release, size, checksum, terms, and project justification are still required before staging.

- `kraken2_bracken_pluspf_16_2026_02_26`: source `REMOTE_SOURCE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `kraken2_zymobiomics_d6306_positive_control_v2`: source `LOCAL_SOURCE_BUNDLE_ONLY`, reuse `REUSE_REVIEW_REQUIRED`
- `amrfinderplus_2025_07_16_1`: source `REMOTE_SOURCE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `gtdbtk`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `checkm2_or_checkm`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `busco_lineages`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `cat_database`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `kraken2_bracken_larger_or_specialized_db`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `metaphlan_chocophlan`: source `DEFERRED_SOURCE_NOTE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `humann_chocophlan_uniref`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `kaiju_protein_database`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `centrifuge_nt_or_custom_index`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `silva_amplicon_reference`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `unite_its_reference`: source `REMOTE_SOURCE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `pr2_18s_reference`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `midori_co1_reference`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `card_rgi`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `deeparg_database`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `antismash_bgc_databases`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `amp_screening_databases`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `abricate_auxiliary_dbs`: source `DEFERRED_SOURCE_CANDIDATE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `greengenes2_dada2_2024_09`: source `REMOTE_SOURCE_RECORDED`, reuse `LICENSE_RECORDED`
- `checkm_legacy_2015_01_16`: source `SOURCE_NOTE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `abricate_legacy_abricate_env`: source `SOURCE_NOTE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `busco_odb12_prokaryote_lineages`: source `REMOTE_SOURCE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `checkm2_v1_1_0`: source `REMOTE_SOURCE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `gtdbtk_r232`: source `REMOTE_SOURCE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`
- `metaphlan_mpa_vjan25_chocophlansgb_202503`: source `REMOTE_SOURCE_RECORDED`, reuse `REUSE_REVIEW_REQUIRED`

## Unregistered Storage Assets

These directories are present under the shared storage root but are not represented by concrete manifest records. They are review evidence only: do not use, delete, or call them verified until source, version/build, checksum, reuse terms, biological reason, owner, and limitations are documented.
Review queue: `/home/ai-pc/Work/Bioinformatics/metagenome/01_metadata/_shared_databases/unregistered_storage_asset_review.tsv`. Queue rows are triage/provenance records, not verification or approval to use the asset.

- `checkv` `/mnt/storage/db/checkv` (6.366 GB; latest modified `2026-07-01T08:06:58+00:00`; recently modified `False`; active processes `0`; review status `DOCUMENTED_EXTERNAL_DO_NOT_USE`; review queue `DOCUMENTED_REVIEW_RECORD`): Leave external and unpromoted; revisit only if a viral genome quality route is selected in a project blueprint or validation plan.
- `genomad` `/mnt/storage/db/genomad` (1.371 GB; latest modified `2026-07-01T08:28:43+00:00`; recently modified `False`; active processes `0`; review status `DOCUMENTED_EXTERNAL_DO_NOT_USE`; review queue `DOCUMENTED_REVIEW_RECORD`): Leave external and unpromoted; revisit only if a virus/plasmid classification route is selected in a project blueprint or validation plan.
- `iphop` `/mnt/storage/db/iphop` (293.7 GB; latest modified `2026-07-03T13:46:43+00:00`; recently modified `False`; active processes `0`; review status `DOCUMENTED_EXTERNAL_DO_NOT_USE`; review queue `DOCUMENTED_REVIEW_RECORD`): Leave external and unpromoted; revisit only if a viral/phage host-prediction route is selected in a project blueprint or validation plan, then review source/reuse, run integrity checks, and add a concrete shared-manifest record if justified.
- `phabox` `/mnt/storage/db/phabox` (2.496 GB; latest modified `2026-07-01T10:10:52+00:00`; recently modified `False`; active processes `0`; review status `DOCUMENTED_EXTERNAL_DO_NOT_USE`; review queue `DOCUMENTED_REVIEW_RECORD`): Leave external and unpromoted; revisit only if a PhaBOX-style phage analysis route is selected in a project blueprint or validation plan.
- `pharokka` `/mnt/storage/db/pharokka` (1.748 GB; latest modified `2026-07-01T08:19:31+00:00`; recently modified `False`; active processes `0`; review status `DOCUMENTED_EXTERNAL_DO_NOT_USE`; review queue `DOCUMENTED_REVIEW_RECORD`): Leave external and unpromoted; revisit only if a phage genome annotation route is selected in a project blueprint or validation plan.
- `phold` `/mnt/storage/db/phold` (12.978 GB; latest modified `2026-07-01T08:57:33+00:00`; recently modified `False`; active processes `0`; review status `DOCUMENTED_EXTERNAL_DO_NOT_USE`; review queue `DOCUMENTED_REVIEW_RECORD`): Leave external and unpromoted; revisit only if a phage protein annotation route is selected in a project blueprint or validation plan.

## Key Findings

- `WARN` `unregistered_storage_assets_present` storage_root: 6 storage root(s) under /mnt/storage/db are not represented by concrete shared-database manifest records; listed size 318.659 GB

## Cleanup Candidates

No cleanup candidates found.

## Report Files

- JSON: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/shared_database_audit.json`
- Manifest records TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/shared_database_audit_manifest_records.tsv`
- Database sheet records TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/shared_database_audit_database_sheets.tsv`
- Unregistered storage assets TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/shared_database_unregistered_storage_assets.tsv`
- Unregistered storage review queue: `/home/ai-pc/Work/Bioinformatics/metagenome/01_metadata/_shared_databases/unregistered_storage_asset_review.tsv`
- Active storage processes TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/shared_database_active_storage_processes.tsv`
- Cleanup candidates TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/shared_database_cleanup_candidates.tsv`

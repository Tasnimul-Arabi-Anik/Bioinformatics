# Work Cache Reference Audit

Status: `PASS`

Generated: `2026-07-06T11:29:51+00:00`

## Summary

- Work directory: `/home/ai-pc/Work/Bioinformatics/metagenome/work`
- Work size: `174.619` GB
- Work task directories: `4124`
- Scanned files: `838`
- Work references: `11`
- Durable references present: `1`
- Durable references missing: `0`
- Promoted storage source references: `1`
- Documented non-reusable work sources: `2`
- Historical reuse-scan candidates: `2`
- Placeholder references: `5`
- Large work files >= threshold: `21`
- Cleanup review candidates: `20`

## Cleanup Position

This audit is non-destructive. Treat listed cleanup candidates as review items, not deletion instructions.
Do not prune `work/` until durable references have been copied, regenerated, or explicitly accepted as disposable.
Documented non-reusable work sources are not preservation requirements, but deleting them is still approval-gated.

## Durable References

- `DURABLE_REFERENCE_PRESENT` `/home/ai-pc/Work/Bioinformatics/metagenome/work/96/6a7c546d067ab7a7453c53cec508ed/MEGAHIT-CAMI1LOW01-CAMI1LOW01.bam` from `08_reports/mag_biological_validation/cami1_low_complexity_read_truth_summary.json:8` exists=`True` size_gb=`8.689`

## Promoted Storage Sources

- `/home/ai-pc/Work/Bioinformatics/metagenome/work/99/71c48bfcc6ca2c7646cdf6dd564d07/amrfinderdb/2025-07-16.1` from `08_reports/workspace_consolidation/20260630_amrfinderplus_storage_copy_verification.json:3` has verified storage successor `/mnt/storage/db/amrfinderplus/2025-07-16.1` via `08_reports/workspace_consolidation/20260630_amrfinderplus_storage_copy_verification.json`

## Documented Non-Reusable Work Sources

- `/home/ai-pc/Work/Bioinformatics/metagenome/work/46/d59fe747d2504933e4990f2a36792a/testdb-kraken2` from `03_databases/external_database_inventory.tsv:3` is documented as non-reusable; do not treat it as a database preservation dependency.
- `/home/ai-pc/Work/Bioinformatics/metagenome/work/stage-b514ca39-399d-45f6-b7d7-abc76f9d02d0/7f/8a0ce7099cc1000e3be6dc4b36d653/testdb-kraken2.tar.gz` from `03_databases/external_database_inventory.tsv:4` is documented as non-reusable; do not treat it as a database preservation dependency.

## Historical Reuse-Scan Candidates

- `/home/ai-pc/Work/Bioinformatics/metagenome/work/stage-*/silva_nr99_v138.2_toSpecies_trainset.fa.gz` from `08_reports/workspace_consolidation/existing_database_reuse_scan_20260703.tsv:10` is historical source-screening evidence, not a current work-cache preservation dependency.
- `/home/ai-pc/Work/Bioinformatics/metagenome/work/*/busco_db` from `08_reports/workspace_consolidation/existing_database_reuse_scan_20260703.tsv:11` is historical source-screening evidence, not a current work-cache preservation dependency.

## Large Work Files

- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/3f/0dfd0dadeec1577998397e7a13facd/MEGAHIT-MBARC26_ILLUMINA-MBARC26_ILLUMINA.bam` (28.735 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/9a/414f8c2635ee058c0a77113b3e3b51/MBARC26_ILLUMINA_run0_fastp_1.fastp.fastq.gz` (19.129 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/9a/414f8c2635ee058c0a77113b3e3b51/MBARC26_ILLUMINA_run0_fastp_2.fastp.fastq.gz` (19.112 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/44/a7267b1af2aa38c4e49ae999044bff/CAMI1LOW01_run0_fastp.fastp.fastq.gz` (9.759 GB), protected refs: `0`
- `PRESERVE_REFERENCED` `/home/ai-pc/Work/Bioinformatics/metagenome/work/96/6a7c546d067ab7a7453c53cec508ed/MEGAHIT-CAMI1LOW01-CAMI1LOW01.bam` (8.689 GB), protected refs: `1`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/16/415826baa211fddf536bb9a7678862/MBARC26_ILLUMINA_run0_phix_removed.unmapped_2.fastq.gz` (4.919 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/16/415826baa211fddf536bb9a7678862/MBARC26_ILLUMINA_run0_phix_removed.unmapped_1.fastq.gz` (4.898 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/0c/97ee27fc4cc33868da2b60ed4004ea/CAMI2MG00_run0_phix_removed.unmapped.fastq.gz` (4.294 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/7f/40ac0643d86fd9996944f7df8e57b7/CAMI2MG00_run0_fastp.fastp.fastq.gz` (4.267 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/1b/d6dde26aeb58e1a0bf4ee0af648d61/MEGAHIT-CAMI2MG00-CAMI2MG00.bam` (4.111 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/e0/e51d3fc2578401eee2ca7258f3f4f9/MEGAHIT-SRR6344962-SRR6344962.bam` (3.253 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/f5/fc958776f5f0bf52fdd187ce5b3ea5/MEGAHIT-SRR6344961-SRR6344961.bam` (2.811 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/0e/1a37f796611fa519eb5147208a1da3/CAMI2MG00-MEGAHIT_ALEoutput.txt` (2.348 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/04/8536de4a6413f93fe629edd47d1992/SRR6344962_run0_fastp_2.fastp.fastq.gz` (1.726 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/04/8536de4a6413f93fe629edd47d1992/SRR6344962_run0_fastp_1.fastp.fastq.gz` (1.696 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/2b/33005681e442d42cda696d6e734eaa/SRR6344961_run0_fastp_2.fastp.fastq.gz` (1.578 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/2b/33005681e442d42cda696d6e734eaa/SRR6344961_run0_fastp_1.fastp.fastq.gz` (1.555 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/bc/b412d516a4a78c1105535222af3d99/SRR19786831_run0_fastp_2.fastp.fastq.gz` (1.36 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/bc/b412d516a4a78c1105535222af3d99/SRR19786831_run0_fastp_1.fastp.fastq.gz` (1.289 GB), protected refs: `0`
- `REVIEW_BEFORE_CLEANUP` `/home/ai-pc/Work/Bioinformatics/metagenome/work/8b/0f9654f34556a4f895b85ccdcaf316/SRR19786832_run0_fastp_2.fastp.fastq.gz` (1.247 GB), protected refs: `0`
- Additional large files are listed in `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/work_cache_reference_audit_large_files.tsv`.

## Issues

No WARN or ERROR issues found.

## Report Files

- JSON: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/work_cache_reference_audit.json`
- References TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/work_cache_reference_audit_references.tsv`
- Large files TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/work_cache_reference_audit_large_files.tsv`
- Cleanup candidates TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/work_cache_reference_audit_cleanup_candidates.tsv`
- Skipped files TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/work_cache_reference_audit_skipped_files.tsv`

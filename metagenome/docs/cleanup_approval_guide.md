# Cleanup Approval Guide

Status: `REVIEW_ONLY`

Guidance reviewed on `2026-07-04`. Treat the timestamp in `08_reports/workspace_consolidation/cleanup_review_packet.md` as the current generated cleanup state after running the refresh commands below.

This workspace has identified cleanup candidates, but no cleanup should happen by default. Candidate lists are evidence for review, not permission to delete, prune, move, or replace files.

## Refresh First

Run the full non-destructive refresh before any cleanup discussion or approval packet:

```bash
bash 09_scripts/35_refresh_workspace_state.sh
```

If you need to debug one component manually, run the complete source-audit set before regenerating the cleanup packet:

```bash
python3 09_scripts/40_audit_future_agent_readiness.py --json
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

## Consolidated Packet

Use `08_reports/workspace_consolidation/cleanup_review_packet.md` as the current reviewer-facing summary before asking for or executing any cleanup approval, and use `08_reports/workspace_consolidation/comprehensive_workspace_readiness_cleanup_candidates.tsv` when an exact machine-readable candidate list is needed. `09_scripts/33_audit_comprehensive_workspace_readiness.py --json` rewrites both from the current component-audit outputs, so refresh audits 40, 28, 36, 29, 30, 31, 34, 16, 07, 11, 37, 32, and the comprehensive roll-up first if the packet timestamp is older than the latest readiness report. The packet ranks approval-ready database symlink cleanup separately from review-only work-cache, Docker, result-root, and metadata candidates; the TSV preserves each candidate source and approval stage. Reviewer-facing cleanup packets and comprehensive roll-up outputs are deliberately excluded from work-cache durable-reference scanning, so mentioning a path there does not make the path preservation evidence.

## Current Gates

| Gate | Current candidates | Source of truth | Cleanup position |
| --- | ---: | --- | --- |
| Duplicate workspace databases | 0 approval-ready | `08_reports/workspace_consolidation/shared_database_cleanup_candidates.tsv` | The approved 2026-07-04 symlink cleanup has already moved the two duplicate Kraken2 copies to storage backup and replaced workspace paths with symlinks. |
| Prepared database symlink cleanup | 0 GB approval-ready | `08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.md` | Current plan should report the prior candidates as already symlinked; use rollback only with explicit approval and the recorded backup root. |
| Work cache review | 10 cleanup candidates; work cache about 136 GB; 1 durable ref; 1 storage-promoted ref; 2 documented non-reusable refs; historical reuse-scan candidates are informational | `08_reports/workspace_consolidation/work_cache_reference_audit.md` | Review-only. Generated roll-up files and historical source-screening scans do not protect work paths; review related run outputs, resume needs, and validation provenance before any deletion. |
| Docker review | 82 tags / 46 unique image IDs | `08_reports/workspace_consolidation/pipeline_tool_readiness_audit.md` | Review-only. Many images are unrelated FetchM/webapp assets; never run global Docker prune. |
| Result root review | 3 zero-size demo/example roots | `08_reports/workspace_consolidation/result_provenance_inventory.md` | Review-only. Check reports, run commands, provenance, and future reproducibility value before deletion. |
| Metadata/samplesheet review | 3 demo/example contexts | `08_reports/workspace_consolidation/metadata_samplesheet_inventory.md` | Review-only. Check raw roots, samplesheets, readiness reports, and example value before deletion. |

## Database Symlink Cleanup State

The duplicate Kraken2 workspace database cleanup was explicitly approved and executed on 2026-07-04. The original workspace paths are now symlinks to `/mnt/storage/db`, and rollback copies are retained at:

```text
/mnt/storage/db/_workspace_backups/metagenome/20260704T131128Z/
```

Do not rerun the execute script unless a refreshed plan reports new approval-ready candidates. Rollback is also state-changing and requires explicit approval plus `METAGENOME_DB_BACKUP_ROOT=/mnt/storage/db/_workspace_backups/metagenome/20260704T131128Z`.

## Review-Only Candidates

Do not remove these without a separate, explicit user approval after reviewing the source report:

- Work cache large files under `work/`, especially MAG validation BAM/FASTQ intermediates. The current work-cache audit reports 10 review-only cleanup candidates after excluding generated roll-up references; documented non-reusable technical caches are not database preservation dependencies but still need explicit deletion approval.
- Docker images listed as unrelated. They may belong to the FetchM/webapp workspace or another project, and tag sizes are not additive because layers and image IDs can be shared.
- Result roots `07_results/_blueprint_demo`, `07_results/_intake_smoke`, and `07_results/project_a`. They are zero-size review candidates, not automatic deletions.
- Metadata/sample contexts `_blueprint_demo`, `_intake_smoke`, and `project_a`. They may still document scaffolding, examples, or validation behavior.

## Never Treat As Cleanup Candidates By Default

Keep these unless a future report and explicit approval say otherwise:

- `07_results/_mag_biological_validation/` and MAG reports.
- `07_results/_publication_reproduction/`, `_paper_reproduction/`, and `_mock_validation/` records that support biological validation or publication reproduction.
- `01_metadata/_shared_databases/` and project database manifests.
- `06_runs/` command provenance.
- Database manifests, database sheets, and storage verification reports.
- Real project raw data and samplesheets.

## After Any Approved Cleanup

After an approved state-changing cleanup, rerun the relevant component audit and the consolidated readiness roll-up. Do not report recovered disk or route readiness from the cleanup command alone.

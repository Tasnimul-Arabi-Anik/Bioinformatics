# Cleanup Review Packet

Status: `REVIEW_ONLY_DO_NOT_EXECUTE`

Prepared from workspace consolidation audits refreshed through `2026-07-06T12:19:13+00:00`.

## Reviewer Position

The workspace is not blocked by disk pressure right now. The practical stance is to keep validated outputs, keep route caches unless a specific cleanup is approved, and avoid turning cleanup into a side project.

- Workspace usage: `367.671` GB of `500.0` GB.
- Workspace filesystem free: `427.683` GB of `1831.666` GB (`76%` used).
- Shared database root: `602.871` GB at `/mnt/storage/db`.
- Shared database filesystem free: `2877.26` GB of `3666.448` GB (`18%` used).
- Current rollup status: `PASS_WITH_LIMITATIONS` with `0` errors and `5` warnings.
- Approval-gated cleanup candidates in the rollup: `108`.
- De-duplicated cleanup filesystem paths: `25` paths / `146.302` GB.
- Approval-ready de-duplicated filesystem paths: `0` paths / `0` GB.

Reviewer-facing cleanup packets and comprehensive roll-up outputs are intentionally excluded from `09_scripts/29_audit_work_cache_references.py` durable-reference scanning. Paths listed there are review evidence only and do not protect or preserve a work-cache file merely because a generated summary mentions them.

De-duplicated path metrics use absolute filesystem paths and keep the largest numeric size when multiple source audits describe the same path. They exclude Docker tags and other non-path identifiers. Source subtotal counts remain useful for provenance, but they are not additive physical disk estimates.

No cleanup class is currently approval-ready. The duplicate-database symlink plan has zero selected rows; all listed work-cache, Docker, result, metadata, and shared-database records are review-only evidence until a refreshed plan says otherwise.

## Approval Boundary

| Boundary | Applies to | What is allowed | What remains blocked |
| --- | --- | --- | --- |
| No approval required | Current report review and audit refresh commands | Reading reports and rerunning non-destructive audits. | Moving, deleting, pruning, downloading large databases, or launching workflows. |
| Explicit database-cleanup approval required | `0` duplicate workspace database candidates; 0 GB ready | No action is currently allowed because the refreshed symlink cleanup plan has zero selected rows. Do not run the execute script unless a future refreshed plan reports approval-ready candidates and the user explicitly approves them. | Any cleanup outside a refreshed generated database symlink script. |
| Separate path-level approval required | `20` work-cache review candidates and `3` result-root review candidates | Only after reviewing provenance, resume value, and exact paths with the user. | Bulk work-cache deletion, result deletion, or cache pruning. |
| Separate owner review required | `82` Docker tag review candidates and `3` metadata/sample review candidates | Only after confirming project ownership and value. | Global Docker prune, broad image removal, or deleting example metadata by default. |

## Cleanup Priority

| Priority | Class | Current evidence | Practical decision |
| --- | --- | --- | --- |
| 1 | Duplicate workspace database copies | `0` ready candidates; `0 GB ready` | No approval-ready database cleanup remains. Preserve current symlinks and rerun the refresh bundle before considering any future database cleanup. |
| 2 | Work cache large files | `20` review candidates totaling `119.271` GB by listed file sizes; work cache 174.619 GB; durable refs 1; storage-promoted refs 1; non-reusable refs 2 | High possible space impact, but not approval-ready. Preserve durable refs, note verified storage-promoted and documented non-reusable sources, and review resume/provenance/scoring needs before any targeted deletion. |
| 3 | Docker image review | `82` tags / 46 unique image IDs | Review-only. Many tags may be unrelated to this workspace; do not run global Docker prune. |
| 4 | Result roots | `3` review candidates; 0.0 GB cleanup candidates; 187.137 GB inventoried under 07_results | Low value to clean. Keep unless the user explicitly wants example scaffolding removed. |
| 5 | Metadata/sample contexts | `3` review candidates; 11 metadata contexts and 39 samplesheets inventoried | Low value to clean. Keep unless the user explicitly wants example scaffolding removed. |

## Database Symlink Cleanup State

The refreshed `shared_database_symlink_cleanup_plan` has no selected candidate rows, so there is no approval-ready database cleanup action to execute.

Do not run `shared_database_symlink_cleanup_execute.sh` from this packet. If a future refresh reports nonzero ready candidates, review the regenerated plan and ask for explicit approval before running it.

Review-only shared-database records:

- `duplicate_database` `kraken2_bracken_pluspf_16_2026_02_26:duplicate_workspace_copy`: `/home/ai-pc/Work/Bioinformatics/metagenome/03_databases/kraken2/pluspf_16_2026-02-26` (`26.684` GB). Approval stage: `REVIEW_REQUIRED`; approval required: `True`. Source class: `REMOTE_SOURCE_RECORDED`; reuse class: `REUSE_REVIEW_REQUIRED`; storage target: `/mnt/storage/db/kraken2/pluspf_16_2026-02-26`.
- `duplicate_database` `kraken2_zymobiomics_d6306_positive_control_v2:duplicate_workspace_copy`: `/home/ai-pc/Work/Bioinformatics/metagenome/03_databases/kraken2/zymobiomics_d6306_positive_control_v2` (`0.347` GB). Approval stage: `REVIEW_REQUIRED`; approval required: `True`. Source class: `LOCAL_SOURCE_BUNDLE_ONLY`; reuse class: `REUSE_REVIEW_REQUIRED`; storage target: `/mnt/storage/db/kraken2/zymobiomics_d6306_positive_control_v2`.

## Work Cache Review

The work cache has the largest possible space impact, but it is deliberately not approval-ready. These files may be needed for Nextflow resume, validation scoring, or reproducing MAG validation details.

Top work-cache review candidates:

| Size GB | Path | Review reason |
| ---: | --- | --- |
| `28.735` | `/home/ai-pc/Work/Bioinformatics/metagenome/work/3f/0dfd0dadeec1577998397e7a13facd/MEGAHIT-MBARC26_ILLUMINA-MBARC26_ILLUMINA.bam` | work cache files may be needed for resume, provenance, or validation scoring |
| `19.129` | `/home/ai-pc/Work/Bioinformatics/metagenome/work/9a/414f8c2635ee058c0a77113b3e3b51/MBARC26_ILLUMINA_run0_fastp_1.fastp.fastq.gz` | work cache files may be needed for resume, provenance, or validation scoring |
| `19.112` | `/home/ai-pc/Work/Bioinformatics/metagenome/work/9a/414f8c2635ee058c0a77113b3e3b51/MBARC26_ILLUMINA_run0_fastp_2.fastp.fastq.gz` | work cache files may be needed for resume, provenance, or validation scoring |
| `9.759` | `/home/ai-pc/Work/Bioinformatics/metagenome/work/44/a7267b1af2aa38c4e49ae999044bff/CAMI1LOW01_run0_fastp.fastp.fastq.gz` | work cache files may be needed for resume, provenance, or validation scoring |
| `4.919` | `/home/ai-pc/Work/Bioinformatics/metagenome/work/16/415826baa211fddf536bb9a7678862/MBARC26_ILLUMINA_run0_phix_removed.unmapped_2.fastq.gz` | work cache files may be needed for resume, provenance, or validation scoring |
| `4.898` | `/home/ai-pc/Work/Bioinformatics/metagenome/work/16/415826baa211fddf536bb9a7678862/MBARC26_ILLUMINA_run0_phix_removed.unmapped_1.fastq.gz` | work cache files may be needed for resume, provenance, or validation scoring |
| `4.294` | `/home/ai-pc/Work/Bioinformatics/metagenome/work/0c/97ee27fc4cc33868da2b60ed4004ea/CAMI2MG00_run0_phix_removed.unmapped.fastq.gz` | work cache files may be needed for resume, provenance, or validation scoring |
| `4.267` | `/home/ai-pc/Work/Bioinformatics/metagenome/work/7f/40ac0643d86fd9996944f7df8e57b7/CAMI2MG00_run0_fastp.fastp.fastq.gz` | work cache files may be needed for resume, provenance, or validation scoring |
| `4.111` | `/home/ai-pc/Work/Bioinformatics/metagenome/work/1b/d6dde26aeb58e1a0bf4ee0af648d61/MEGAHIT-CAMI2MG00-CAMI2MG00.bam` | work cache files may be needed for resume, provenance, or validation scoring |
| `3.253` | `/home/ai-pc/Work/Bioinformatics/metagenome/work/e0/e51d3fc2578401eee2ca7258f3f4f9/MEGAHIT-SRR6344962-SRR6344962.bam` | work cache files may be needed for resume, provenance, or validation scoring |

Before any work-cache cleanup, inspect `08_reports/workspace_consolidation/work_cache_reference_audit.md`, confirm related result outputs and run commands are durable, distinguish `DURABLE_REFERENCE_PRESENT`, `PROMOTED_STORAGE_SOURCE_PRESENT`, and `DOCUMENTED_NON_REUSABLE_WORK_SOURCE`, decide whether resume is still valuable, then ask for explicit path-level approval.

## Docker Review

Docker cleanup is not a metagenome-workspace action yet. Docker tag sizes are not additive because tags can share layers and image IDs. Do not use `docker system prune`, `docker image prune`, or bulk `docker rmi` for this goal without a separate owner review and explicit approval.

## Low-Value Demo Cleanup

These candidates are zero-size review items. They are not worth spending time on unless the user asks for a cleaner tree.

Result roots:
- `/home/ai-pc/Work/Bioinformatics/metagenome/07_results/_blueprint_demo` (`review_demo_or_smoke`, `0.0` GB).
- `/home/ai-pc/Work/Bioinformatics/metagenome/07_results/_intake_smoke` (`review_demo_or_smoke`, `0.0` GB).
- `/home/ai-pc/Work/Bioinformatics/metagenome/07_results/project_a` (`review_example_project`, `0.0` GB).

Metadata/sample contexts:
- `00_raw/_blueprint_demo;01_metadata/_blueprint_demo;02_samplesheets/_blueprint_demo` (`demo_or_example_metadata`, `0.0` GB).
- `00_raw/_intake_smoke;01_metadata/_intake_smoke;02_samplesheets/_intake_smoke` (`demo_or_example_metadata`, `0.0` GB).
- `00_raw/project_a;01_metadata/project_a;02_samplesheets/project_a` (`demo_or_example_metadata`, `0.0` GB).

## Keep By Default

Do not treat the following as cleanup targets by default:

- MAG validation results and reports under `07_results/_mag_biological_validation/` and `08_reports/mag_biological_validation/`.
- Publication, paper-reproduction, mock-validation, and technical-validation outputs that support route claims.
- `06_runs/` command provenance and wrapper logs.
- Real project data, BMC run outputs, BMC metadata, and BMC samplesheets.
- Database manifests, database sheets, storage verification reports, and `/mnt/storage/db` assets.
- Any Docker image tied to current nf-core validation or another active workspace.

## Current Non-Cleanup Next Steps

- Keep route status at `PASS_WITH_LIMITATIONS` until primary pins and project-specific databases are stronger.
- Keep using the workspace-local `nf-core` CLI and ShellCheck environments for inspection and static checks; they are documented in `docs/future_agent_runbook.md` and the pipeline/tool audit.
- For BMC, Greengenes2 2024.09 DADA2 taxonomy is now staged, checksum-verified, and used by completed `run_003_greengenes2_taxonomy`; report it as modern ASV taxonomy only, not strict manuscript-comparable legacy Greengenes OTU reproduction.
- Do not add, update, or select GTDB-Tk, CheckM/CheckM2, BUSCO, CAT, HUMAnN, CARD/RGI, DeepARG, antiSMASH, or other large resources until a project blueprint or validation plan records the biological need, interpreted output, source, size, terms, and limitations. Already-staged databases still require project-specific selection before interpretation.

## Source Files

- `08_reports/workspace_consolidation/comprehensive_workspace_readiness.md`
- `08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.md`
- `08_reports/workspace_consolidation/work_cache_reference_audit.md`
- `08_reports/workspace_consolidation/pipeline_tool_readiness_audit.md`
- `08_reports/workspace_consolidation/result_provenance_inventory.md`
- `08_reports/workspace_consolidation/metadata_samplesheet_inventory.md`
- `docs/cleanup_approval_guide.md`

# Future Agent Quickstart

Status: `CORE_WGS_ROUTES_TECHNICALLY_VALIDATED_WITH_LIMITATIONS`

Last updated: `2026-07-06`

## Five-Minute Start

Run the light checks first:

```bash
bash 09_scripts/00_check_system.sh
python3 09_scripts/03_audit_wgs_workspace.py --json
```

Then inspect the route and database matrices:

```bash
column -t -s $'\t' 01_metadata/_workspace_capabilities/wgs_biological_question_matrix.tsv | less -S
column -t -s $'\t' 01_metadata/_workspace_capabilities/database_tool_registry.tsv | less -S
column -t -s $'\t' 01_metadata/_workspace_capabilities/future_agent_task_shortcuts.tsv | less -S
```

For manuscript/reporting assets from existing evidence:

```bash
python3 09_scripts/05_generate_wgs_manuscript_assets.py --force
sed -n '1,220p' docs/manuscript_reporting_checklist.md
```

For accessory-genome route readiness:

```bash
python3 09_scripts/06_audit_wgs_accessory_routes.py --json
sed -n '1,220p' 08_reports/workspace_readiness/accessory_route_readiness.md
```

For direct pangenome/core-phylogeny analysis and reviewer-style figures from GFF files:

```bash
python3 09_scripts/check_pangenome_phylogeny_route.py --json
sed -n '1,260p' docs/pangenome_phylogeny_pipeline.md
```

## Default Decision Flow

1. Identify the biological question.
2. Choose the matching row from the question matrix.
3. Check whether required databases are registered under `/mnt/storage/db`.
4. Create a project blueprint with `09_scripts/01_init_workspace.sh --project <project>`.
5. Fill `01_metadata/<project>/master_metadata.csv` and route/database decisions.
6. Generate route samplesheets with `09_scripts/02_make_wgs_samplesheets.py`.
7. Run the route wrapper.
8. Assert outputs with `09_scripts/04_assert_wgs_run_outputs.py`.
9. Generate reporting assets with `09_scripts/05_generate_wgs_manuscript_assets.py` or adapt its source-table pattern for the project report.
10. For plasmid, prophage, mobile-element, defense, CRISPR, virulence, or pangenome questions, run the accessory route audit before adding tools or databases.

## Default Routes

| Need | First route | Notes |
| --- | --- | --- |
| Contig-only bacterial genome summary | Bactopia assembly mode | Route technically validated by Bactopia official test; still requires project-specific biological interpretation. |
| Raw paired-end isolate reads | Bactopia reads mode | Technical PASS for QC, assembly, annotation, AMR, MLST, and sketching on official test data. |
| Bacterial assembly/annotation validation | nf-core/bacass | Technical PASS on official nf-core test after resume from transient upstream download timeout. |
| Reference mapping and SNP output | nf-core/bactmap | Technical PASS on one-sample compatibility test; official test profile is blocked by a missing upstream FASTA URL. |
| SNP phylogeny/cohort analysis | Bactopia Snippy tool | Technical 7-sample cohort fixture passed; biological outbreak thresholds still require organism/project review. |
| Same-species pangenome plus core/core-SNP trees from GFFs | Direct Panaroo/IQ-TREE route | Use `09_scripts/run_pangenome_phylogeny.sh`; FetchM/FetchM2 metadata can drive strain, source, and country labels. |
| Many biological questions | Question matrix | Do not invent a route before checking the matrix. |

## Validation Snapshot

Detailed status is recorded in `08_reports/workspace_readiness/route_validation_status.md`.

| Route | Status | Evidence |
| --- | --- | --- |
| Bactopia v4.0.0 | `TECHNICAL_PASS` | `08_reports/workspace_readiness/bactopia_test_assertion.json` |
| nf-core/bacass 2.6.0 | `TECHNICAL_PASS_AFTER_RESUME` | `08_reports/workspace_readiness/bacass_test_assertion.json` |
| nf-core/bactmap 1.0.0 official test | `BLOCKED_UPSTREAM_TEST_DATA_MISSING` | Missing `NCTC13799.fna` URL in pinned test profile. |
| nf-core/bactmap 1.0.0 compatibility test | `TECHNICAL_PASS_SINGLE_SAMPLE_LIMITED` | `08_reports/workspace_readiness/bactmap_compat_single_assertion.json` |
| Bactopia Snippy cohort tool | `TECHNICAL_COHORT_PASS_WITH_LIMITATIONS` | `08_reports/workspace_readiness/bactopia_snippy_cohort_assertion.json` |
| Bactopia DefenseFinder tool | `TECHNICAL_PASS_WITH_LIMITATIONS` | `08_reports/workspace_readiness/accessory_defensefinder_validation.json` |
| Direct MinCED CRISPR route | `TECHNICAL_PASS_WITH_LIMITATIONS` | `08_reports/workspace_readiness/accessory_crispr_minced_validation.json` |

Accessory route status is summarized in `08_reports/workspace_readiness/accessory_route_readiness.md` after running `09_scripts/06_audit_wgs_accessory_routes.py`.

## Reporting Snapshot

The reporting layer is lightweight and uses existing evidence only. It writes reusable TSVs, PNG/SVG figures, manifests, and starter methods/results text under `08_reports/manuscript_synthesis/`. It is designed to reduce future setup and writeup overhead, not to create new biological claims.

## Overengineering Guard

Stop adding tools if an existing route already answers the question with interpretable output. Expand the workspace only when a concrete biological question, validation route, or manuscript claim needs a missing capability.

## Shared Database Rule

All canonical WGS/metagenome/phage databases belong under `/mnt/storage/db`. This workspace should store symlinks, manifests, and route-specific config references, not large duplicate copies.

## Nextflow Compatibility

Bactopia v4.0.0 requires a newer Java/Nextflow combination than the global default on this machine. The WGS wrappers automatically use:

- Java 17: `04_workflows/java17_env`
- Nextflow: `NXF_VER=26.04.4`
- Workflow cache: `04_workflows/nextflow_home`

Do not change the global Java installation for WGS runs. The pinned nf-core/bactmap 1.0.0 compatibility command uses `NXF_VER=25.04.6` because that older pipeline does not parse under Nextflow 26.04.4 on this workstation. Bactopia Snippy tool validation uses the cached Bactopia v4.0.0 Snippy workflow path directly because plain `nextflow run bactopia/bactopia --wf snippy` does not dispatch to the tool script on this workstation.

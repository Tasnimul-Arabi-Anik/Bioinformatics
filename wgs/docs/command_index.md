# Command Index

## Workspace Checks

| Command | Purpose |
| --- | --- |
| `bash 09_scripts/00_check_system.sh` | Check core commands, directories, disk, and shared DB root. |
| `python3 09_scripts/03_audit_wgs_workspace.py --json` | Audit WGS bootstrap files, matrices, shared DB symlink, and route wrappers. |
| `python3 09_scripts/06_audit_wgs_accessory_routes.py --json` | Audit plasmid, prophage, mobile-element, defense, CRISPR, virulence, ABRicate, and pangenome route readiness. |
| `python3 09_scripts/check_pangenome_phylogeny_route.py --json` | Check the direct Panaroo/IQ-TREE pangenome and phylogeny route, including the known Panaroo env and optional Roary status. |
| `bash smoke_test.sh` | Run static checks and the WGS audit. |
| `sed -n '1,220p' 08_reports/workspace_readiness/route_validation_status.md` | Review current route validation evidence and limitations. |

## Manuscript Reporting

| Command | Purpose |
| --- | --- |
| `python3 09_scripts/05_generate_wgs_manuscript_assets.py --force` | Generate route evidence, biological-question coverage, Snippy SNP-distance summaries, PNG/SVG figures, manifests, and starter methods/results text from existing WGS evidence. |
| `sed -n '1,220p' docs/manuscript_reporting_checklist.md` | Review WGS-specific reporting and interpretation requirements before manuscript claims. |

## Setup and Samplesheets

| Command | Purpose |
| --- | --- |
| `bash 09_scripts/01_init_workspace.sh --project <project>` | Create project folders and copy metadata templates. |
| `python3 09_scripts/02_make_wgs_samplesheets.py --metadata 01_metadata/<project>/master_metadata.csv --project <project> --force` | Generate Bactopia, bacass, bactmap, and assembly-list inputs from master metadata. |

## Pipeline Wrappers

| Command | Purpose |
| --- | --- |
| `bash 09_scripts/run_bactopia.sh --samples <fofn> --outdir <dir>` | Run pinned Bactopia with Docker/Nextflow for a multi-sample Bactopia FOFN. |
| `bash 09_scripts/run_bactopia.sh --sample <sample> --r1 <R1> --r2 <R2> --outdir <dir>` | Run pinned Bactopia with Docker/Nextflow for one paired-end sample. |
| `bash 09_scripts/run_bacass.sh --input <csv> --outdir <dir>` | Run pinned nf-core/bacass with Docker/Nextflow. |
| `bash 09_scripts/run_bactmap.sh --input <csv> --outdir <dir> --reference <fasta>` | Run pinned nf-core/bactmap with Docker/Nextflow 25.04.6 by default. |
| `bash 09_scripts/run_wgs_contigs_standard.sh --project <project> --assemblies <tsv> --outdir <dir>` | Run the standard contig route using Bactopia one assembly at a time. |
| `bash 09_scripts/run_wgs_reads_standard.sh --project <project> --samples <fofn> --outdir <dir>` | Run the standard paired-read Bactopia route using a Bactopia FOFN. |
| `bash 09_scripts/run_pangenome_phylogeny.sh --project <project> --gff-dir <gff_dir> --metadata <FetchM_metadata>` | Run direct Panaroo pangenome analysis, IQ-TREE core/core-SNP trees, and manuscript-style pangenome/phylogeny figures using FetchM/FetchM2 labels. |

For pangenome reviewer-style figures and methods, read:

```bash
sed -n '1,260p' docs/pangenome_phylogeny_pipeline.md
```

The Bactopia and bacass wrappers set `JAVA_HOME=04_workflows/java17_env` and `NXF_VER=26.04.4` when the local Java 17 environment exists. The bactmap wrapper defaults to `NXF_VER=25.04.6` because nf-core/bactmap 1.0.0 does not parse under 26.04.4 on this machine.

## Assertions

| Command | Purpose |
| --- | --- |
| `python3 09_scripts/04_assert_wgs_run_outputs.py --route bactopia --result-dir <dir>` | Check that a WGS route produced non-empty outputs and provenance files. |
| `python3 09_scripts/04_assert_wgs_run_outputs.py --route bactopia_snippy --result-dir 07_results/_validation/bactopia_snippy_cohort/results` | Re-check Bactopia Snippy cohort SNP distance and IQ-TREE validation outputs. |
| `python3 09_scripts/04_assert_wgs_run_outputs.py --route bactmap --result-dir 07_results/_validation/bactmap_compat_single/results` | Re-check the completed bactmap compatibility output. |

After asserting outputs for a project, run `05_generate_wgs_manuscript_assets.py` on the current workspace evidence or adapt its source-table pattern for the project-specific report directory.

## Validation Commands

| File | Purpose |
| --- | --- |
| `06_runs/_validation/commands/10_bactopia_test.sh` | Official Bactopia test/starter command. |
| `06_runs/_validation/commands/20_bacass_test.sh` | nf-core/bacass test profile command. |
| `06_runs/_validation/commands/30_bactmap_test.sh` | Exact nf-core/bactmap official test profile attempt; blocked on missing upstream test FASTA as of 2026-07-06. |
| `06_runs/_validation/commands/31_bactmap_compat_test.sh` | Bounded nf-core/bactmap compatibility test using tiny public Bacteroides inputs and `NXF_VER=25.04.6`. |
| `06_runs/_validation/commands/40_bactopia_snippy_cohort_test.sh` | Bounded Bactopia Snippy cohort validation using the official `bactopia-tests` fixture; validates 7-sample core SNP distances and IQ-TREE output. |
| `06_runs/_validation/commands/50_accessory_route_validation.sh` | Bounded direct ABRicate validation against existing ResFinder, VFDB, and PlasmidFinder databases; no downloads. |
| `06_runs/_validation/commands/51_defensefinder_route_validation.sh` | Bounded Bactopia DefenseFinder validation on existing Bactopia test output; caches DefenseFinder/CasFinder model tar under `/mnt/storage/db/defensefinder/`. |
| `06_runs/_validation/commands/52_crispr_minced_validation.sh` | Bounded direct MinCED validation for CRISPR array and spacer extraction using a synthetic positive control and existing Bactopia assembly. |

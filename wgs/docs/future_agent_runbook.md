# Future Agent Runbook

## New Project

```bash
bash 09_scripts/01_init_workspace.sh --project <project>
cp templates/master_metadata.csv 01_metadata/<project>/master_metadata.csv
```

Fill the metadata with absolute paths or symlinks to reads/assemblies. Then run:

```bash
python3 09_scripts/02_make_wgs_samplesheets.py \
  --metadata 01_metadata/<project>/master_metadata.csv \
  --project <project> \
  --force
```

This writes `bactopia_workspace_inputs.tsv` for planning/single-sample launch decisions. It is not an official Bactopia `--samples` FOFN.

## Contig-Only Route

Use this when bacterial assemblies already exist:

```bash
bash 09_scripts/run_wgs_contigs_standard.sh \
  --project <project> \
  --assemblies 02_samplesheets/<project>/wgs_assemblies.tsv \
  --outdir 07_results/<project>/bactopia_contigs/run_001
```

## Raw Read Route

Use this when paired isolate reads exist:

```bash
bash 09_scripts/run_wgs_reads_standard.sh \
  --project <project> \
  --samples 02_samplesheets/<project>/bactopia_samples.fofn \
  --outdir 07_results/<project>/bactopia_reads/run_001
```

For Bactopia multi-sample runs, use a Bactopia-compatible FOFN produced by `bactopia prepare` when the Bactopia CLI is available, or run single samples directly through `run_bactopia.sh --sample ... --r1 ... --r2 ...`.

## nf-core Validation Routes

Official and compatibility test commands are documented in `06_runs/_validation/commands/`. Current route status is summarized in `08_reports/workspace_readiness/route_validation_status.md`.

Use:

```bash
bash 06_runs/_validation/commands/10_bactopia_test.sh
bash 06_runs/_validation/commands/20_bacass_test.sh
bash 06_runs/_validation/commands/31_bactmap_compat_test.sh
bash 06_runs/_validation/commands/40_bactopia_snippy_cohort_test.sh
```

Do not rely on `30_bactmap_test.sh` as a PASS signal until the upstream nf-core/bactmap 1.0.0 test FASTA URL is repaired or replaced by a documented official test update.

Use `40_bactopia_snippy_cohort_test.sh` for the currently passed cohort SNP/tree route. It validates technical Snippy core-SNP, SNP distance, and IQ-TREE outputs on the bounded Bactopia fixture; it is not biological outbreak validation.

## Output Assertion

After any route run:

```bash
python3 09_scripts/04_assert_wgs_run_outputs.py \
  --route bactopia \
  --result-dir 07_results/<project>/bactopia_reads/run_001 \
  --json-output 08_reports/<project>/bactopia_reads_run_001_assertion.json
```

Assertions are technical checks only. A biological PASS still requires a truth set, known expected result, or documented project-specific interpretation.

## Manuscript Reporting

After route assertions are present, generate workspace-level reporting starters:

```bash
python3 09_scripts/05_generate_wgs_manuscript_assets.py --force
```

Use `docs/manuscript_reporting_checklist.md` before adapting the generated tables, figures, or methods/results skeleton to a real project. Validation fixture figures are examples of route capability, not project biology.

## Accessory-Genome Routes

Before plasmid, prophage, mobile-element, defense-system, CRISPR, virulence, or pangenome work:

```bash
python3 09_scripts/06_audit_wgs_accessory_routes.py --json
```

The audit prefers cached Bactopia tools and registered `/mnt/storage/db` assets. The bounded ABRicate validation command is:

```bash
bash 06_runs/_validation/commands/50_accessory_route_validation.sh
```

This validates only direct ABRicate execution on an existing test assembly. It does not validate Bactopia plasmidfinder, MOB-suite, Phispy, or pangenome biological interpretation.

The bounded DefenseFinder route validation command is:

```bash
bash 06_runs/_validation/commands/51_defensefinder_route_validation.sh --force
```

This validates Bactopia DefenseFinder execution on the existing Bactopia test output and caches the Bactopia-created DefenseFinder/CasFinder model tar under `/mnt/storage/db/defensefinder/bactopia_v4.0.0_models`. It is a technical route check for WGS_Q014, not a biological claim that the validation isolate has antiviral defense systems.

The bounded CRISPR array/spacer validation command is:

```bash
bash 06_runs/_validation/commands/52_crispr_minced_validation.sh --force
```

This validates direct MinCED execution on a tiny synthetic positive control and the existing Bactopia test assembly. It is a technical route check for WGS_Q015; it does not perform spacer target matching or infer CRISPR-Cas function, immunity, or phenotype.

## Database Updates

Use `docs/shared_database_update_runbook.md`. Do not download into the WGS workspace. Stage or register canonical databases under `/mnt/storage/db`, then update `01_metadata/_workspace_capabilities/database_tool_registry.tsv`.

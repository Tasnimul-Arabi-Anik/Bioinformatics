# AGENTS.md - Metagenome Workspace Rules

## Mission

This workspace is for reproducible metagenomics analysis using existing, validated pipelines wherever possible.

Primary pipelines:

- nf-core/taxprofiler: shotgun taxonomic profiling
- nf-core/mag: metagenome assembly, binning, and MAG recovery
- nf-core/ampliseq: 16S, ITS, 18S, CO1, and other amplicon analysis
- nf-core/funcscan: ARG, BGC, AMP, and functional screening from contigs or MAGs

## Main Rule

Do not build a new full pipeline first. Use nf-core/Nextflow pipelines and add only small helper scripts, configs, templates, and documentation.

## Future Agent Start Rule

- Read `docs/future_agent_quickstart.md`, `docs/future_agent_runbook.md`, and `docs/command_index.md` before adding new scripts, downloading data, or changing pipeline behavior.
- Use `01_metadata/_workspace_capabilities/supported_analysis_matrix.tsv`, `database_tool_shortcuts.tsv`, and `future_agent_task_shortcuts.tsv` to check what is already ready before opening long historical reports.
- Prefer existing helpers from the command index over writing one-off analysis code.
- When a new reusable helper is justified, update `docs/command_index.md` and the relevant route documentation in the same change.
- The current CAMI2 sample 0 pilot has alignment-based proxy bin scoring; do not report it as formal CAMI/AMBER, CheckM, or GTDB-Tk accuracy unless that specific scoring has been implemented and documented.

## Biological Meaningfulness

Do not install or run a pipeline, database, or tool just because it is available. Choose tools from the biological question, sample type, expected signal, and interpretability of the output.

Before adding a new tool or database, document:

- What biological question it answers.
- What input it requires.
- What output will be interpreted.
- What database/version makes the result meaningful.
- What known limitation could affect interpretation.

## Do Not Do

- Do not overwrite raw data.
- Do not delete user files.
- Do not hard-code sample names.
- Do not create a web app.
- Do not create a large custom framework.
- Do not mix project-specific results into reusable scripts.
- Do not silently ignore missing files.
- Do not assume databases exist without checking.
- Do not place generated outputs outside this workspace unless the user explicitly asks.
- Do not pre-install large databases or pipelines without a concrete project need.
- Prefer symlinks or config references to existing large databases over duplicate copies.
- Record the real path, version, build date, and checksum for linked external assets when available.
- Do not link host executables into pipeline runs unless the nf-core pipeline explicitly supports that mode.

## Multi-Project Layout

Use project subdirectories so existing inputs and outputs can remain in place while another project is added:

- `00_raw/<project>/` original data only
- `01_metadata/<project>/` project metadata
- `02_samplesheets/<project>/` generated pipeline input sheets
- `06_runs/<project>/<pipeline>/` run records
- `07_results/<project>/<pipeline>/` pipeline outputs

Reusable shared resources stay at top level:

- `03_databases/` versioned databases
- `04_workflows/` Nextflow workflow caches and optional workflow notes
- `05_configs/` Nextflow configs
- `09_scripts/` helper scripts
- `docs/` documentation

## Disk Budget

The current workspace budget is 500 GB. Scripts should warn or refuse to start large runs when current workspace usage is already at or above that limit. Do not add automatic deletion or cleanup of user data.

## Coding Rules

- Bash scripts must use `set -euo pipefail`.
- Python scripts must use `argparse`.
- Scripts must print useful error messages.
- Scripts must be reusable across projects.
- Validate file paths before writing samplesheets.
- Keep scripts readable and short.
- Every script must support `--help` or have clear usage comments.
- Prefer absolute paths in generated samplesheets.
- Do not overwrite generated files unless a `--force` option or explicit user request is present.

## Integration Validation Rules

- Run static checks before integration tests.
- Use official small nf-core test inputs first.
- Pin every executed pipeline release.
- Record data, workflow, command, and container provenance.
- Do not download production databases for smoke tests.
- Never interpret technical success as biological validation.
- Never report a validation as passed without checking pipeline-specific outputs.
- Never prune caches or delete work automatically.
- Do not place public validation data in `00_raw/`.
- Keep validation runs separate from real projects under `_validation` paths.
- Do not replace primary validation pins silently; use documented compatibility pins and separate `-compat` outputs when a primary pin is blocked.
- Record whether a PASS came from primary validation or compatibility validation.

## Biological Validation Rules

- Use a documented truth set or known-composition mock community before interpreting real-project biology.
- Keep public mock-validation data under `07_results/_mock_validation/`, not `00_raw/`, unless the user explicitly promotes it to project input.
- Start with the smallest biologically meaningful validation route, usually taxonomic recovery before assembly or functional screening.
- Do not run MAG or funcscan validation on a tiny shotgun DNA standard unless the biological question justifies it.
- Prefer existing databases by path or symlink over duplicate database copies.
- Never call a mock-community run biologically passed unless expected organisms, unexpected taxa, abundance behavior, database provenance, and limitations are reviewed.

## MAG Biological Validation Rules

- Use `docs/mag_biological_validation_goal.md` and `01_metadata/_mag_biological_validation/mag_candidate_registry.tsv` before any biological MAG validation run.
- Run `09_scripts/16_mag_candidate_audit.py` after adding or changing MAG candidates.
- Prefer a truth-set benchmark before a natural real-paper MAG dataset, because assembly/binning claims need objective comparison.
- Do not download CAMI, JGI, SRA, ENA, or large MAG-catalog data until exact URLs, compressed size, truth-set files, expected disk use, and reuse terms are recorded.
- Keep MAG biological-validation inputs and outputs under `_mag_biological_validation` or `_mock_validation`, never under `00_raw`, unless the user explicitly promotes them to project data.
- A technical `nf-core/mag` PASS is not a biological MAG PASS.
- Use `09_scripts/17_assert_mag_reproduction.py` before reporting any MAG run as PASS/PASS_WITH_LIMITATIONS.
- Do not add CheckM, GTDB-Tk databases, or other large MAG databases merely to improve a score; document the biological question and disk impact first.
- Large MAG catalog papers can guide reporting standards, but do not use them as runnable workstation validation unless a bounded subset is defined.
- Use `09_scripts/18_prepare_cami_mag_validation.py` for CAMI2 toy mouse-gut source planning and artifact downloads.
- Use `09_scripts/19_prepare_cami2_raw_mag_run.py` to record exact CAMI2 FRL read-archive URLs, stage a bounded raw-read subset, extract FASTQs, and write the nf-core/mag samplesheet before any CAMI2 raw-read MAG run.
- Use `09_scripts/21_score_cami2_alignment_truth.py` for CAMI2 sample-0 alignment-based label transfer before claiming bin-level MAG biological validation from the current pilot.
- Use `09_scripts/22_cami2_amber_style_summary.py` to create AMBER-ready derived binning files and workspace AMBER-style summaries after script 21.
- Official CAMI AMBER 2.0.7 is staged in `04_workflows/amber_env_py311`; use this environment, not `04_workflows/amber_env`, for CAMI2 AMBER runs.
- The current official AMBER result uses derived alignment-transfer truth labels; do not describe it as validation against the original CAMI pooled PC gold-standard assembly, and do not call it CheckM or GTDB-Tk output.
- Report script-21 and script-22 purity/recovery/completeness values as workspace proxy metrics; report `amber_env_py311` outputs as official AMBER metrics on derived labels only.
- For the first CAMI2 MAG biological run, defer GTDB-Tk, BUSCO, CheckM, CheckM2, CAT databases, and MaxBin2 unless the biological question and disk impact are documented.
- For CAMI2 resume verification after a successful run, use `NXF_OFFLINE=true` when cached assets are present to avoid transient remote nf-core custom-config fetch failures.
- Comprehensive MAG validation may use large data, but stop if projected workspace usage exceeds 450 GB or the 500 GB hard cap is at risk.

## Paper Reproduction Rules

- Use `docs/paper_reproduction_plan.md` and `01_metadata/_paper_reproduction/paper_reproduction_manifest.tsv` before downloading paper datasets.
- Use `docs/ten_publication_reproduction_goal.md` and `01_metadata/_publication_reproduction/publication_reproduction_registry.tsv` for the broader 10-publication readiness goal.
- Run `09_scripts/11_publication_reproduction_registry.py` after adding or changing publication candidates.
- Run `09_scripts/07_paper_reproduction_audit.py` before any paper-reproduction download or workflow run.
- Use `09_scripts/08_prepare_paper_reproduction.py --id <reproduction_id> --download` for bounded public-paper input staging after the audit passes.
- Keep public paper-reproduction data and outputs under `07_results/_paper_reproduction/`, never under `00_raw/`.
- Reproduce bounded paper claims with clear expected results; do not try to recreate every figure unless that is the selected claim.
- For real amplicon manuscript reproductions, reuse `09_scripts/07_compare_real_manuscript_amplicon.py` and `09_scripts/10_plot_amplicon_reproduction.py` before writing new one-off analysis code.
- Before writing new downstream code for a publication, screen for author-provided scripts, notebooks, workflow docs, and supplementary code; record the result in the registry and audit files.
- Prefer author code only when it is inspectable, biologically aligned, licensed or clearly reusable, and safer than a small workspace helper; otherwise use it as provenance/parameter documentation.
- Do not execute arbitrary author code until it has been inspected and its environment, inputs, outputs, and disk needs are documented.
- External microbiome/metagenome software and repositories may be used as ideas or provenance, but do not copy large frameworks into this workspace. Prefer nf-core/containerized execution and import only small, licensed, reusable helpers that solve repeated workspace gaps.
- Before adding any external tool, database, or script, document the biological question, input type, interpreted output, version/database need, expected disk use, license or reuse status, and known interpretation limitation.
- Do not infer body sites, treatment groups, or case/control labels from accession names alone. Require article, SRA/BioSample, supplement, or author-code evidence and record the confidence in a metadata audit.
- Keep `AGENTS.md` as durable project rules. Put paper-specific evidence, sample mappings, and interpretation details in `01_metadata/`, `08_reports/`, or `docs/`.
- For amplicon reproductions, expensive optional outputs such as alpha-rarefaction should be kept only when they support a manuscript figure or quality decision; otherwise document why they were skipped.
- Record regenerated figures under the relevant `08_reports/real_manuscript_reproduction/<project>/figures/` directory.
- Record DOI, raw data URLs, checksums, workflow versions, database provenance, commands, logs, and comparison metrics for each paper.
- Do not claim broad workspace readiness until at least 10 publication records have PASS/PASS_WITH_LIMITATIONS/FAIL/BLOCKED reports with honest limitations, and the summary names which workflow routes are still unvalidated.

## Project Blueprint Rules

- For a new real project, create a blueprint with `09_scripts/23_create_project_blueprint.py --project <project>` before generating samplesheets or running pipelines.
- Run `09_scripts/24_audit_project_blueprint.py --project <project>` before the project readiness audit.
- Do not enable a route unless `project_route_decisions.tsv` states the biological question, required input, pipeline, version, first-run scope, and database/reference need.
- Do not mark a database as selected unless `database_decision_manifest.tsv` records version/build, path or URL, source, biological reason, expected size where known, and interpretation limitation.
- Reuse command stubs under `06_runs/<project>/commands/` before writing new launch commands.
- Keep blueprint files project-specific under `01_metadata/<project>/` and `06_runs/<project>/`; keep reusable templates under `templates/`.
- Treat blueprint `WARN` as a manual planning gate and blueprint `FAIL` as blocking.

## Project Readiness Rules

- Run `09_scripts/05_project_readiness_audit.py` before any real project analysis.
- Treat `FAIL` as blocking; do not run pipelines until errors are fixed.
- Treat `WARN` as a manual decision gate, especially for database choice, MAG recovery, ampliseq primers, and funcscan interpretation.
- Do not generate samplesheets from invalid metadata.
- Keep readiness reports under `08_reports/project_readiness/<project>/`.
- Keep real project samplesheets under `02_samplesheets/<project>/`.
- Do not use mock-validation databases, including the Zymo positive-control Kraken2 database, for real environmental samples.
- For a new real project, start with `python3 09_scripts/23_create_project_blueprint.py --project <project>` and the intake guide before writing samplesheets; use `01_init_workspace.sh --project` only for folder-only setup.
- Prefer absolute paths or symlinks for large existing FASTQ files; do not duplicate data just to satisfy workspace layout.
- The first shotgun run should be a small taxprofiler pilot under `07_results/<project>/taxprofiler/pilot_001` before MAG recovery or funcscan.
- A prepared PlusPF-16 Kraken2/Bracken database is acceptable as a bounded first-pass shotgun profiling database, but do not treat it as publication-ready without reviewing sample type, read length, unclassified fraction, contaminants, and whether a larger or more specialized database is biologically justified.
- Use `09_scripts/06_prepare_taxprofiler_database.py --plan` before downloading shared taxprofiler databases.

## Validation

After changing anything, run relevant checks:

```bash
bash smoke_test.sh
bash 09_scripts/00_check_system.sh
python3 -m py_compile 09_scripts/*.py
```

If `shellcheck` exists:

```bash
shellcheck 09_scripts/*.sh smoke_test.sh
```

## Done Means

A task is complete only when:

- Files are created in the correct place.
- Commands are documented.
- Checks pass or missing dependencies are clearly reported.
- The user can run the next command without guessing.

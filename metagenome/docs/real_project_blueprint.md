# Real Project Blueprint

Use a project blueprint before launching real metagenomics analyses. The blueprint records route choices, database decisions, planned commands, and reporting gaps in reusable files so future agents can run standard workflows without writing new one-off code.

## Create A Blueprint

```bash
python3 09_scripts/23_create_project_blueprint.py --project <project>
python3 09_scripts/24_audit_project_blueprint.py --project <project>
```

The generator creates:

- `01_metadata/<project>/master_metadata.csv`
- `01_metadata/<project>/project_route_decisions.tsv`
- `01_metadata/<project>/database_decision_manifest.tsv`
- `01_metadata/<project>/project_methods_checklist.tsv`
- `06_runs/<project>/project_run_manifest.tsv`
- `06_runs/<project>/commands/*.sh`
- project folders under `02_samplesheets/`, `06_runs/`, `07_results/`, and `08_reports/`

It does not download data, run workflows, or modify raw files.

## Decision Order

1. Define the biological question and input type.
2. Fill `01_metadata/<project>/master_metadata.csv` with real sample paths or stable symlinks.
3. Review `project_route_decisions.tsv` and enable only routes that answer the question.
4. Review `database_decision_manifest.tsv`; select only databases with documented version/build, path or URL, source URL, expected size, required input, interpreted output, license/reuse terms, biological reason, and known limitation. Rows marked `candidate` may point to verified shared assets under `/mnt/storage/db`, but they are not selected until the project biological question justifies them.
5. Fill `project_methods_checklist.tsv` with the applicable manuscript/reporting standard before interpretation: STORMS for human microbiome studies, STREAMS for environmental, synthetic, or non-human host-associated studies, and MIxS/MIMARKS/MIMS/MIMAG contextual metadata as appropriate. Use `docs/manuscript_reporting_checklist.md` as the local gate.
6. Review `06_runs/<project>/project_run_manifest.tsv`; every planned route should have a launch command, an output assertion command, an assertion output path, and a reporting gate.
7. Run the blueprint audit.
8. Run the readiness audit and generate samplesheets only after blocking issues are fixed.

## Route Guidance

Use `shotgun_taxonomy` first for most shotgun projects. It gives a bounded view of sample composition, contamination, host signal, and unclassified fraction before expensive assembly or functional interpretation.

Use `shotgun_mag` only when assembly and binning are biologically meaningful: enough sequencing depth, appropriate sample complexity, and a question that needs genome-resolved output. Do not install large CheckM, CheckM2, BUSCO, CAT, or GTDB-Tk databases until the expected interpretation and disk cost are recorded.

Use `amplicon` for 16S, ITS, 18S, CO1, or related marker-gene data. Primer pair, marker region, and reference database must be recorded before analysis.

Use `functional_screening` for contigs or MAG FASTA files when genes, ARGs, BGCs, AMPs, or other functions are the stated endpoint. Absence claims require special caution because assembly quality and database scope strongly affect sensitivity.

Use `longread_support` only when platform and read-quality details justify long-read handling.

## Audit Statuses

- `PASS`: blueprint structure is complete and no obvious decision gaps were found.
- `WARN`: the project can continue planning, but a biological, database, metadata, or command decision remains.
- `FAIL`: required files, columns, routes, or disk gates are missing or invalid.

The audit also checks `project_methods_checklist.tsv` for required columns, known status values, core manuscript/reporting items, evidence paths, notes, and open decision gates. Warnings are expected for a new project. Treat them as decision gates before running real analyses.

## Next Commands

After the blueprint audit, run:

```bash
python3 09_scripts/05_project_readiness_audit.py --project <project>
python3 09_scripts/05_project_readiness_audit.py --project <project> --write-samplesheets
```

Then use the command stubs under `06_runs/<project>/commands/` and replace any required environment variables such as database sheet paths, `TAXPROFILER_EXTRA_ARGS`, or primer sequences. For taxprofiler, the selected database sheet and classifier flags must match: the default is `--run_kraken2 --run_bracken`, while the MetaPhlAn sheet requires `TAXPROFILER_EXTRA_ARGS="--run_metaphlan"`. After a run finishes, execute the matching assertion stub before interpreting results:

Launch stubs rerun the readiness audit with `--assert-route <route>` before starting nf-core. The guard blocks ineligible routes, such as MAG for an amplicon-only project, and blocks route warnings unless `METAGENOME_ACCEPT_ROUTE_WARNINGS=yes` is set after documented review.

```text
11_taxprofiler_assert.sh
21_mag_assert.sh
31_ampliseq_assert.sh
41_funcscan_assert.sh
```

Passing these stubs proves route-specific technical output/provenance only. Biological interpretation still needs the database decision manifest, methods checklist, and reporting gate.

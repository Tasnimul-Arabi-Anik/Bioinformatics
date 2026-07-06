# Project Readiness Gate

Run the project readiness audit before launching a real nf-core analysis. The audit checks metadata, paths, input types, and route suitability without modifying raw data or starting a pipeline. Blueprint warnings are planning gates: resolve route and database decisions before treating readiness output as permission to run a biological analysis.

## Basic Workflow

Create a project blueprint first:

```bash
python3 09_scripts/23_create_project_blueprint.py --project project_a
python3 09_scripts/24_audit_project_blueprint.py --project project_a
```

Edit the metadata so `project` is `project_a` and input paths point to real files, usually under `00_raw/project_a/`. Also review `project_route_decisions.tsv` and `database_decision_manifest.tsv` before generating samplesheets.

List discovered project folders:

```bash
python3 09_scripts/05_project_readiness_audit.py --list-projects
```

Audit a project without writing samplesheets:

```bash
python3 09_scripts/05_project_readiness_audit.py --project project_a
```

For automation, print the same readiness summary schema as JSON:

```bash
python3 09_scripts/05_project_readiness_audit.py --project project_a --json
```

Launch stubs use `--assert-route <route>` before starting nf-core. That assertion fails if the route has no eligible rows or no executable next command; route warnings require `METAGENOME_ACCEPT_ROUTE_WARNINGS=yes` after reviewing and documenting the manual decision.

If the report has no blocking errors, write route-specific samplesheets:

```bash
python3 09_scripts/05_project_readiness_audit.py \
  --project project_a \
  --write-samplesheets \
  --force
```

Reports are written to:

```text
08_reports/project_readiness/<project>/
```

Generated samplesheets are written to:

```text
02_samplesheets/<project>/
```

## Status Meaning

- `PASS`: metadata and input paths are structurally ready, with no warnings.
- `WARN`: inputs are usable, but a manual decision remains before analysis.
- `FAIL`: fix blocking issues before generating samplesheets or running pipelines.

Common `WARN` examples:

- A taxprofiler database sheet is not available yet.
- MAG recovery is possible from shotgun data, but needs a biological justification.
- Ampliseq primer/marker details still need confirmation.
- Ampliseq taxonomy is intentionally gated until a selected marker taxonomy-reference row is marked `ready`; if a row is only `planned`, the report keeps a WARN until the reference is staged/run or explicitly marked ready.
- Funcscan input exists, but contig/MAG quality should be reviewed.

Common `FAIL` examples:

- Missing metadata columns.
- Missing FASTQ or FASTA paths.
- Shotgun or amplicon row missing `read2`.
- Unsupported `input_type`.
- Empty input files.
- Workspace usage at or above the 500 GB cap.

## First Route Choice

For unknown shotgun projects, start with taxonomic profiling, not MAG recovery:

1. Run readiness audit.
2. Create a biologically appropriate taxprofiler database sheet.
3. Run taxprofiler on a small first batch or complete small project.
4. Inspect QC, unclassified fraction, host/contaminant signal, and dominant taxa.
5. Decide whether assembly, binning, or functional screening is justified.

Do not use the Zymo positive-control database for real environmental samples. It is only for the D6306 mock validation.


If no project-specific taxprofiler database sheet exists, the readiness audit chooses the first available sheet in this order: `03_databases/taxprofiler/<project>_databases.csv`, `02_samplesheets/<project>/taxprofiler_databases.csv`, the storage-backed shared PlusPF starter sheet, the storage-backed MetaPhlAn sheet only when the project database decision selects marker-based MetaPhlAn profiling, then the legacy workspace starter sheet.

Use this storage-backed shared starter sheet for new first-pass commands when it exists:

```text
03_databases/taxprofiler/pluspf_16_2026-02-26_storage_databases.csv
```

Use this storage-backed MetaPhlAn sheet only after a project database decision selects marker-based MetaPhlAn profiling:

```text
03_databases/taxprofiler/metaphlan_mpa_vJan25_CHOCOPhlAnSGB_202503_storage_databases.csv
```

The legacy workspace sheet remains a fallback for historical reproduction or when the storage-backed sheet has not been prepared:

```text
03_databases/taxprofiler/pluspf_16_2026-02-26_databases.csv
```

Create or refresh the bounded PlusPF database only after reviewing the database plan and disk use:

```bash
python3 09_scripts/06_prepare_taxprofiler_database.py --plan
python3 09_scripts/06_prepare_taxprofiler_database.py --download pluspf-16 --verify --extract --write-sheet
```

Use PlusPF-16 as a first-pass broad Kraken2/Bracken database. Generated taxprofiler pilot stubs default `TAXPROFILER_EXTRA_ARGS` to `--run_kraken2 --run_bracken`; set `TAXPROFILER_EXTRA_ARGS="--run_metaphlan"` when using the MetaPhlAn sheet. For a manuscript analysis, confirm that the selected profiler/database is biologically appropriate for the sample type and read length, or replace it with a project-specific database sheet.

## Output Files

Each audit writes:

```text
readiness_report.md
readiness_summary.json
readiness_issues.tsv
route_recommendations.tsv
```

The Markdown report contains the next suggested command for each eligible route, the selected or leading database decision when a project manifest provides one, and route-specific gate codes when warnings or errors apply. For ampliseq projects with a database decision manifest, the taxonomy-reference warning is emitted until a selected marker reference is marked `ready`; otherwise it names the leading candidate and keeps taxonomy interpretation blocked. `route_recommendations.tsv` carries the same `database_decision`, `route_issue_codes`, `route_issue_messages`, `next_command`, `assertion_command`, `assertion_output`, and `reporting_gate` columns for machine-readable review. When a project run manifest has route-specific assertion outputs, readiness prefers that manifest path over a generic default so rerun stubs and assertion targets stay aligned. Ineligible routes keep the samplesheet path and reporting gate for context, but leave `next_command`, `assertion_command`, and `assertion_output` blank so a future agent does not launch a route with no usable inputs. Generated launch stubs also call `--assert-route` to enforce that contract at execution time. Treat commands for MAG, ampliseq, and funcscan as gated recommendations, not automatic next steps.

After a route run completes, use the matching assertion command recorded in the readiness report and `06_runs/<project>/project_run_manifest.tsv` before interpretation. The manifest also records the assertion output path and the reporting gate that must be satisfied before manuscript-style claims.

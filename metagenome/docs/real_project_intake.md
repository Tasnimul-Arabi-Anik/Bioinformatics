# Real Project Intake

Use this workflow when adding a real metagenomics project. It keeps raw data unchanged, supports multiple projects, and starts with a documented blueprint before samplesheets, downloads, or workflow runs.

## 1. Create Project Folders

Choose a short project name using letters, numbers, dots, underscores, or hyphens.

```bash
python3 09_scripts/23_create_project_blueprint.py --project project_a
python3 09_scripts/24_audit_project_blueprint.py --project project_a
```

This creates folders plus reusable decision files:

```text
00_raw/project_a/
01_metadata/project_a/master_metadata.csv
01_metadata/project_a/project_route_decisions.tsv
01_metadata/project_a/database_decision_manifest.tsv
01_metadata/project_a/project_methods_checklist.tsv
02_samplesheets/project_a/
06_runs/project_a/project_run_manifest.tsv
06_runs/project_a/commands/
07_results/project_a/
```

The script never deletes files and does not overwrite an existing blueprint file unless `--force` is used. Folder-only initialization is still available with `bash 09_scripts/01_init_workspace.sh --project project_a`, but the blueprint route is preferred for real projects.

## 1b. Review Route And Database Decisions

Before filling large metadata tables, review:

```text
01_metadata/project_a/project_route_decisions.tsv
01_metadata/project_a/database_decision_manifest.tsv
```

Enable only the route that answers the biological question, and select databases only after recording version, source, expected size, biological reason, and known limitations. A `candidate` database row is available for review, not permission to run or interpret that route.

## 2. Decide How Input Files Are Referenced

For new data that belongs only to this workspace, place original FASTQ files under:

```text
00_raw/project_a/
```

For large data that already exists elsewhere on the workstation, do not duplicate it by default. Use absolute paths in `master_metadata.csv`, or create clearly named symlinks under `00_raw/project_a/` and record the real target path in `notes`.

Do not move, rename, trim, compress, or otherwise modify original FASTQ files during intake.

## 3. Fill Shotgun Metadata

Edit:

```text
01_metadata/project_a/master_metadata.csv
```

For paired-end shotgun reads, each sample row should use:

```text
sample,project,input_type,platform,read1,read2,host,group,source,collection_date,notes
```

Use `input_type=shotgun`. Use absolute paths or workspace-relative paths for `read1` and `read2`. Keep sample names stable and avoid spaces.

## 4. Audit Before Generating Samplesheets

Run:

```bash
python3 09_scripts/05_project_readiness_audit.py --project project_a
```

Fix all `ERROR` items before running any pipeline. Treat `WARN` items as manual gates, especially database choice, host signal, MAG recovery, and functional interpretation.

Reports are written to:

```text
08_reports/project_readiness/project_a/
```

## 5. Generate Samplesheets

After the audit has no blocking errors:

```bash
python3 09_scripts/05_project_readiness_audit.py \
  --project project_a \
  --write-samplesheets \
  --force
```

This writes route-specific samplesheets under:

```text
02_samplesheets/project_a/
```

## 6. Run the First Shotgun Pilot

Use the prepared PlusPF-16 Kraken2/Bracken sheet for exploratory first-pass taxonomic profiling:

```bash
env NXF_VER=25.04.8 bash 09_scripts/run_taxprofiler.sh \
  --samplesheet 02_samplesheets/project_a/taxprofiler_samplesheet.csv \
  --databases 03_databases/taxprofiler/pluspf_16_2026-02-26_storage_databases.csv \
  --outdir 07_results/project_a/taxprofiler/pilot_001 \
  --pipeline-version 2.0.0 \
  -- --run_kraken2 --run_bracken
```

The readiness report also prints the suggested pilot command for eligible shotgun projects.

## 7. Interpret Before Expanding

Review the pilot output before running MAG recovery or functional screening:

- FastQC and MultiQC read quality.
- Kraken2 unclassified fraction.
- Bracken top species and likely contaminants.
- Whether host reads or host removal are relevant.
- Whether PlusPF-16 is sufficient for the project or a project-specific database is needed.
- Whether assembly depth and biological question justify `nf-core/mag`.

A successful pilot proves the workspace can process the project and recover plausible first-pass taxa. It does not prove final biological conclusions.

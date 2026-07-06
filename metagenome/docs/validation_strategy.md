# Validation Strategy

This document separates static workspace checks, technical integration validation, and biological validation.

## Static Validation

Static validation checks that this workspace is internally consistent before any online workflow is launched. It includes folder checks, script syntax checks, Python compilation, Docker and Nextflow availability, write permissions, and disk-budget checks.

Static checks do not prove that an nf-core pipeline can run. They only prove that the local wrapper environment is coherent enough to attempt a controlled integration test.

## Integration Validation

Integration validation runs one small official nf-core test profile for each primary analysis route:

- `nf-core/taxprofiler` for shotgun taxonomic profiling
- `nf-core/mag` for assembly and MAG-oriented processing
- `nf-core/ampliseq` for marker-gene amplicon analysis
- `nf-core/funcscan` for functional screening of contigs or MAGs

The tests use pinned releases from `05_configs/pipeline_versions.env`, Docker, and the nf-core pipelines' own test inputs. The validation driver also pins the Nextflow runtime with `NXF_VER` so nf-core plugin requirements are reproducible inside `04_workflows/nextflow_home/`. The first validation source is the official nf-core test profile because it is small, maintained with the pipeline release, and designed to exercise the workflow without downloading production-scale databases or arbitrary public datasets.

## Technical Versus Biological Validation

A successful nf-core test profile proves that the selected pipeline release can execute in this workspace with Docker, that expected result files are produced, and that the workspace can record logs and provenance.

It does not prove biological accuracy on real samples. It does not validate that a database is appropriate for a study, that expected taxa or genes are recovered from real samples, or that abundance estimates are biologically meaningful.

Biological validation requires a second-stage mock-community or truth-set dataset. See `docs/mock_community_validation_plan.md`.

## Why Releases Are Pinned

Executed validation runs must use explicit releases, not `latest`, `dev`, `master`, or an unpinned revision. Pinning makes the command, results, and provenance reproducible and prevents a future pipeline change from silently altering the validation result.

Current operational pins:

- taxprofiler: 2.0.0
- mag: 5.4.2
- ampliseq: 2.17.0
- funcscan: 3.0.0

Historical blocked validation records are retained for taxprofiler 2.0.1 and ampliseq 2.18.0. Do not use those releases for new default commands until the blocker is resolved and the route is revalidated.

## What Each Test Proves

Taxprofiler uses `test_minimal,docker` plus `--run_kraken2`. The minimal profile disables profilers by default, so Kraken2 is explicitly enabled to force a real taxonomic classification output. This proves the taxonomic profiling route can execute and publish non-empty Kraken2 output.

MAG uses `test,docker`. This proves the assembly route can execute and produce a non-empty assembled FASTA plus pipeline QC or provenance output. A tiny technical test is not expected to produce publication-quality MAGs.

Ampliseq uses `test,docker`. This proves the amplicon route can execute and publish non-empty ASV or feature-table output plus QC/provenance output.

Funcscan uses `test,docker`. This proves the functional-screening route can execute and publish non-empty annotation or screening output from the official test profile.

## Storage Locations

Validation outputs are kept separate from real projects:

- Results: `07_results/_validation/<pipeline>-<version>/`
- Logs: `10_logs/validation/`
- Reports: `08_reports/validation/`
- Launch directories: `06_runs/_validation/<pipeline>-<version>/`
- Nextflow workflow cache: `04_workflows/nextflow_home/`
- Nextflow work directory: `work/`

Do not place public validation data in `00_raw/`.

## Rerunning With Resume

Plan the commands first:

```bash
bash 09_scripts/validate_nfcore_examples.sh --plan
```

Run one validation:

```bash
bash 09_scripts/validate_nfcore_examples.sh --run taxprofiler
```

Run all validations:

```bash
bash 09_scripts/validate_nfcore_examples.sh --run all
```

Parallel validation is supported for workstations with enough CPU and memory:

```bash
bash 09_scripts/validate_nfcore_examples.sh --run all --parallel --jobs 2
```

Keep `--jobs` modest because each Nextflow pipeline also parallelizes internally and all runs share Docker, disk, and the workspace work directory.

Rerun all validations using cached work where possible:

```bash
bash 09_scripts/validate_nfcore_examples.sh --run all --resume
```

When candidate releases are blocked by upstream packaging or live test-resource failures, use compatibility mode for a bounded validation rerun. Promote a compatibility release to an operational pin only after the evidence and documentation are updated together:

```bash
bash 09_scripts/validate_nfcore_examples.sh --plan --compatibility
bash 09_scripts/validate_nfcore_examples.sh --run all --compatibility
```

Compatibility mode writes separate `-compat` outputs and is documented in `docs/technical_validation_blockers.md`. A compatibility PASS proves only that a comparable bounded route can execute with pinned versions and checked outputs; it does not repair the blocked candidate release. As of 2026-07-01, taxprofiler 2.0.0 and ampliseq 2.17.0 were promoted to operational defaults after their PASS evidence was documented, while the blocked 2.0.1 and 2.18.0 records remain historical evidence.

After each successful initial run, the validation script reruns the same command with `-resume` and checks the log for cached processes. Reporting tasks may rerun while compute-heavy tasks are cached.

## Safety and Disk Limits

The workspace has a 500 GB soft cap. The validation driver refuses to start when current workspace usage is at or above that cap. It also requires at least 50 GB free disk for `--run all`.

The validation driver never deletes existing results, work directories, Docker images, or caches. It never runs `docker system prune` and never installs software.

## Investigating Failed Tests

For a failure:

1. Read the pipeline-specific wrapper log in `10_logs/validation/`.
2. Read the Nextflow log recorded next to it.
3. Inspect the generated JSON status file in `08_reports/validation/`.
4. Check `docker system df` and free disk space.
5. Check whether the failure is a network/container pull problem, a pipeline schema problem, or a real task failure.
6. Do not switch to an unpinned newer release unless the pinned release is intentionally updated and documented.

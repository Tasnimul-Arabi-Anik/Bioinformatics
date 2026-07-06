# Technical Validation Blockers

Last updated: 2026-07-01.

This document records why the originally attempted nf-core validation releases did not all produce clean PASS results, and what bounded compatibility checks were allowed. These compatibility checks are technical smoke tests only; they do not replace biological validation on known-composition data.

This is historical blocker evidence, not the current operational pin table. Current operational pins for new commands live in `05_configs/pipeline_versions.env` and are summarized in `docs/analysis_routes.md`.

## Historical Candidate Release Status

| Pipeline | Candidate release | Status | Cause | Compatibility action |
|---|---:|---|---|---|
| taxprofiler | 2.0.1 | BLOCKED | The pinned pipeline config requests `nf-schema@2.7.2`; the expected GitHub release asset `nf-schema-2.7.2.zip` returned 404 on 2026-06-25. | Test `taxprofiler 2.0.0`, which uses `nf-schema@2.5.1`, in separate `-compat` results. |
| ampliseq | 2.18.0 | BLOCKED | Same `nf-schema@2.7.2` plugin packaging problem. | Test `ampliseq 2.17.0`, which uses `nf-schema@2.5.1`, in separate `-compat` results. |
| funcscan | 3.0.0 | FAIL | The official `test` profile enables AMP screening and the DRAMP downloader failed parsing current live DRAMP content with `TypeError: expected string or bytes-like object, got float`. | Keep release `3.0.0`, but run a bounded ARG-only compatibility command with official test inputs, fARGene enabled, and AMP/BGC disabled. |
| mag | 5.4.2 | FAIL with output assertion PASS | The official test profile produced non-empty assemblies, but the trace contains an ignored `MAXBIN2` task failure with exit status 255. The pinned config explicitly ignores MaxBin2 exit 1/255. | Keep release `5.4.2`, but run compatibility mode with `--skip_maxbin2 true` to validate assembly/provenance without the known ignored MaxBin2 failure. |

## Evidence

Candidate-release run logs are under `10_logs/validation/`; status JSON files are under `08_reports/validation/`.

Observed log evidence:

- taxprofiler: `ERROR ~ Plugin nf-schema with version @2.7.2 does not exist in the repository`.
- ampliseq: `ERROR ~ Plugin nf-schema with version @2.7.2 does not exist in the repository`.
- funcscan: `NFCORE_FUNCSCAN:FUNCSCAN:AMP:AMP_DATABASE_DOWNLOAD` failed in `ampcombi_download.py` while parsing DRAMP.
- mag: `NFCORE_MAG:MAG:BINNING:MAXBIN2 (test_minigut_sample2)` failed with exit status 255 and was ignored by the pipeline.

Local cached release evidence:

- `nf-core/taxprofiler 2.0.1` declares `id 'nf-schema@2.7.2'`.
- `nf-core/ampliseq 2.18.0` declares `id 'nf-schema@2.7.2'`.
- `nf-core/mag 5.4.2` declares `id 'nf-schema@2.5.1'` and configures `MAXBIN2` with `errorStrategy = { task.exitStatus in [1, 255] ? 'ignore' : 'retry' }`.
- `nf-core/funcscan 3.0.0` test config enables `run_arg_screening = true` and `run_amp_screening = true`; AMP defaults to DRAMP when no local AMPcombi database is supplied.

Lightweight upstream checks on 2026-06-25:

- `https://github.com/nextflow-io/nf-schema/releases/download/2.7.2/nf-schema-2.7.2.zip` returned HTTP 404.
- `https://github.com/nextflow-io/nf-schema/releases/download/2.5.1/nf-schema-2.5.1.zip` returned HTTP 200 after redirect.
- `nf-core/taxprofiler 2.0.0` declares `nf-schema@2.5.1`.
- `nf-core/ampliseq 2.17.0` declares `nf-schema@2.5.1`.

## Compatibility Commands

Plan the commands:

```bash
bash 09_scripts/validate_nfcore_examples.sh --plan --compatibility
```

Run one compatibility test:

```bash
bash 09_scripts/validate_nfcore_examples.sh --run taxprofiler --compatibility
```

Run all compatibility tests sequentially:

```bash
bash 09_scripts/validate_nfcore_examples.sh --run all --compatibility
```

Controlled parallel mode is allowed, but start with two concurrent runs:

```bash
bash 09_scripts/validate_nfcore_examples.sh --run all --compatibility --parallel --jobs 2
```

Compatibility outputs are separate from primary validation outputs and use `-compat` result directories, logs, and JSON files where applicable.

## Compatibility Validation Results

The compatibility suite was run on 2026-06-25 with:

```bash
bash 09_scripts/validate_nfcore_examples.sh --run all --compatibility --parallel --jobs 2
```

Final compatibility statuses:

| Pipeline | Compatibility route | Status | Output assertion | Resume | Checked output type |
|---|---|---|---|---|---|
| taxprofiler | `2.0.0`, `test_minimal,docker`, Kraken2 enabled | PASS | PASS | PASS | Non-empty Kraken2 reports |
| funcscan | `3.0.0`, `test_minimal,docker`, ARG fARGene-only | PASS | PASS | PASS | Non-empty fARGene ARG outputs |
| ampliseq | `2.17.0`, `test,docker` | PASS | PASS | PASS | Non-empty ASV tables/sequences and QIIME2 artifacts |
| mag | `5.4.2`, `test,docker`, `--skip_maxbin2 true` | PASS | PASS | PASS | Non-empty MEGAHIT/SPAdes assemblies |

These results show the workstation and workspace can execute bounded nf-core routes with Docker, provenance, output assertions, and resume behavior. On 2026-07-01, the passing taxprofiler 2.0.0 and ampliseq 2.17.0 compatibility releases were promoted to operational defaults in `05_configs/pipeline_versions.env`; the blocked taxprofiler 2.0.1 and ampliseq 2.18.0 records remain here as retained evidence.

## Interpretation

A compatibility PASS means this workstation can execute a comparable bounded technical route with Docker, official nf-core test inputs, pinned versions, checked outputs, and provenance. It does not mean the blocked candidate release has been fixed, and it does not prove biological accuracy. A compatibility release may become an operational default only after the pin change is documented in `pipeline_versions.env`, route docs, templates, and regenerated readiness audits.

The next biological step remains mock-community validation with a known composition or truth set.

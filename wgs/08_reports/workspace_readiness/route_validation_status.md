# WGS Route Validation Status

Checked: `2026-07-06`

This report records technical route readiness only. It is not a biological validation report.

## Summary

| Route | Pin | Status | Output | Assertion |
| --- | --- | --- | --- | --- |
| Bactopia | `v4.0.0` | `TECHNICAL_PASS` | `07_results/_validation/bactopia_test` | `08_reports/workspace_readiness/bactopia_test_assertion.json` |
| nf-core/bacass | `2.6.0` | `TECHNICAL_PASS_AFTER_RESUME` | `07_results/_validation/bacass_test` | `08_reports/workspace_readiness/bacass_test_assertion.json` |
| nf-core/bactmap official test | `1.0.0` | `BLOCKED_UPSTREAM_TEST_DATA_MISSING` | `07_results/_validation/bactmap_test` | none; no PASS claimed |
| nf-core/bactmap compatibility | `1.0.0` | `TECHNICAL_PASS_SINGLE_SAMPLE_LIMITED` | `07_results/_validation/bactmap_compat_single/results` | `08_reports/workspace_readiness/bactmap_compat_single_assertion.json` |
| Bactopia Snippy cohort tool | `v4.0.0` | `TECHNICAL_COHORT_PASS_WITH_LIMITATIONS` | `07_results/_validation/bactopia_snippy_cohort/results` | `08_reports/workspace_readiness/bactopia_snippy_cohort_assertion.json` |

## Commands

```bash
bash 06_runs/_validation/commands/10_bactopia_test.sh
bash 06_runs/_validation/commands/20_bacass_test.sh
bash 06_runs/_validation/commands/31_bactmap_compat_test.sh
bash 06_runs/_validation/commands/40_bactopia_snippy_cohort_test.sh
```

Assertions:

```bash
python3 09_scripts/04_assert_wgs_run_outputs.py --route bactopia --result-dir 07_results/_validation/bactopia_test --json-output 08_reports/workspace_readiness/bactopia_test_assertion.json --json
python3 09_scripts/04_assert_wgs_run_outputs.py --route bacass --result-dir 07_results/_validation/bacass_test --json-output 08_reports/workspace_readiness/bacass_test_assertion.json --json
python3 09_scripts/04_assert_wgs_run_outputs.py --route bactmap --result-dir 07_results/_validation/bactmap_compat_single/results --json-output 08_reports/workspace_readiness/bactmap_compat_single_assertion.json --json
python3 09_scripts/04_assert_wgs_run_outputs.py --route bactopia_snippy --result-dir 07_results/_validation/bactopia_snippy_cohort/results --json-output 08_reports/workspace_readiness/bactopia_snippy_cohort_assertion.json --json
```

## Route Notes

Bactopia v4.0.0 passed the official test profile with Java 17 and `NXF_VER=26.04.4`. Outputs include QC, assembly, Prokka annotation, AMRFinderPlus, MLST, sketching, merged summaries, logs, and run provenance.

Bactopia Snippy v4.0.0 passed a bounded 7-sample cohort fixture from `https://github.com/bactopia/bactopia-tests` under the MIT license. Inputs and checksums are staged under `07_results/_validation/bactopia_snippy_cohort/input`. The final passing run used the cached Snippy tool workflow path directly, produced per-sample Snippy outputs, `snippy-core/core-snp.aln.gz`, `snippy-core/core-snp.vcf.gz`, `core-snp.distance.tsv`, and `core-snp.treefile`, and was asserted in `08_reports/workspace_readiness/bactopia_snippy_cohort_assertion.json`. Earlier failed attempts in the same validation folder document that top-level `nextflow run bactopia/bactopia --wf snippy` did not dispatch to the Snippy tool script and that unused Gubbins CLI parameters were rejected by typed validation.

nf-core/bacass 2.6.0 passed the official test profile after `-resume`. The first attempt was interrupted by a transient upstream GitHub test FASTQ download timeout, not by a local workflow error. Outputs include Unicycler assemblies, BUSCO summaries, MultiQC, and pipeline provenance.

nf-core/bactmap 1.0.0 official `-profile test,docker` is blocked because the pinned test profile references a missing upstream reference URL:

```text
https://raw.githubusercontent.com/nf-core/test-datasets/bactmap/genome/NCTC13799.fna
```

The compatibility test stages tiny public nf-core module test data from:

```text
https://raw.githubusercontent.com/nf-core/test-datasets/modules/data/genomics/prokaryotes/bacteroides_fragilis/
```

The compatibility test uses `NXF_VER=25.04.6` because nf-core/bactmap 1.0.0 does not parse under Nextflow 26.04.4 on this workstation. It validates reference indexing, read QC, mapping, BAM sorting/indexing/stats, VCF generation/filtering, pseudogenome creation, and MultiQC. It does not validate multi-isolate SNP phylogeny or outbreak clustering.

A failed two-sample compatibility attempt is retained under `07_results/_validation/bactmap_compat` and `04_workflows/work/bactmap_compat` for provenance only. It is not a PASS artifact: the second tiny test sample produced an empty filtered VCF, which triggered the pinned bactmap pseudogenome helper to fail before final reporting.

## Known Limitations

- These are technical route checks, not biological PASS claims.
- Bactopia and bacass official tests are small and do not prove project-specific correctness.
- The bactmap compatibility test is single-sample; Bactopia Snippy now provides a passed bounded cohort SNP/tree route, but nf-core/bactmap cohort phylogeny itself remains unvalidated.
- The Bactopia Snippy cohort PASS is a technical fixture result, not a same-species biological outbreak threshold validation.
- Large production databases remain centralized under `/mnt/storage/db`; this WGS workspace stores references, wrappers, logs, and small validation outputs only.

# WGS Analysis Routes

Use the question matrix first. These are the default route families.

## Bactopia

Use for broad bacterial isolate WGS. It covers read handling, QC, assembly, annotation, sketching, sequence typing, AMR, and selected species-specific workflows.

Default pin: `v4.0.0`

Validation status: `TECHNICAL_PASS` from `06_runs/_validation/commands/10_bactopia_test.sh`, asserted in `08_reports/workspace_readiness/bactopia_test_assertion.json`.

Bactopia Snippy tool status: `TECHNICAL_COHORT_PASS_WITH_LIMITATIONS` from `06_runs/_validation/commands/40_bactopia_snippy_cohort_test.sh`, asserted in `08_reports/workspace_readiness/bactopia_snippy_cohort_assertion.json`. This validates core SNP alignment, VCF, SNP distance matrix, and IQ-TREE output on a 7-sample Bactopia fixture; it is not biological outbreak validation.

Source:

- https://bactopia.io/
- https://github.com/bactopia/bactopia
- https://bactopia.io/full-guide/
- https://bactopia.io/bactopia-tools/

## nf-core/bacass

Use for bacterial assembly and annotation route validation and as a narrower nf-core alternative to Bactopia.

Default pin: `2.6.0`

Validation status: `TECHNICAL_PASS_AFTER_RESUME` from `06_runs/_validation/commands/20_bacass_test.sh`, asserted in `08_reports/workspace_readiness/bacass_test_assertion.json`.

Source:

- https://nf-co.re/bacass

## nf-core/bactmap

Use for same-species reference mapping, variant calling, pseudogenome creation, and phylogeny. Requires a biologically appropriate reference genome.

Default pin: `1.0.0`

Validation status: official test is `BLOCKED_UPSTREAM_TEST_DATA_MISSING`; compatibility route is `TECHNICAL_PASS_SINGLE_SAMPLE_LIMITED` from `06_runs/_validation/commands/31_bactmap_compat_test.sh`, asserted in `08_reports/workspace_readiness/bactmap_compat_single_assertion.json`.

Use `NXF_VER=25.04.6` for the pinned bactmap 1.0.0 compatibility route. The single-sample compatibility run validates mapping, BAM stats, VCF generation/filtering, pseudogenome creation, and MultiQC. It does not validate bactmap cohort SNP phylogeny or outbreak clustering; use the Bactopia Snippy cohort validation as the currently passed cohort SNP/tree route.

Source:

- https://nf-co.re/bactmap

## Direct Tool Use

Direct conda or host tools are allowed only when the pipeline route does not expose the required output clearly. Register direct use in the run manifest and prefer existing conda environments over new installs.

## Accessory-Genome Routes

Run the accessory audit before adding tools or databases:

```bash
python3 09_scripts/06_audit_wgs_accessory_routes.py --json
```

Default posture:

- Use cached Bactopia tools first for plasmidfinder, MOB-suite, Phispy, DefenseFinder, ABRicate, and pangenome work when the route has been validated for the project.
- Use direct ABRicate only as a bounded fallback for ResFinder/VFDB/PlasmidFinder-style BLAST screens, with database and threshold limitations stated.
- Use Bactopia DefenseFinder for WGS_Q014 when antiviral defense systems are the selected question; model cache provenance is `/mnt/storage/db/defensefinder/bactopia_v4.0.0_models`, and the bounded route validation is `06_runs/_validation/commands/51_defensefinder_route_validation.sh`.
- Use direct MinCED for WGS_Q015 when CRISPR array and spacer extraction is the selected question; no database is required for detection, and spacer-target matching remains deferred until a target database is selected.
- Do not install accessory databases speculatively; register `/mnt/storage/db` path, version, source, reuse terms, and limitation before use.

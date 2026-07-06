# MAG Biological Validation Goal

This workspace has technical `nf-core/mag` validation and a bounded CAMI2 sample-0 biological MAG validation with official CAMI AMBER 2.0.7 output on derived alignment-transfer binning files. The remaining long-term goal is to scale cautiously or add heavier MAG QC only when biologically justified, while preserving the 500 GB workspace cap and avoiding claims that the data do not support.

## Current Status

- Workspace size at planning time: about 54 GB; after CAMI2, CAMI1, and MBARC26 validation artifacts and work cache, about 319 GB.
- Workspace cap: 500 GB.
- Comprehensive-mode disk gate: new downloads are allowed when they improve biological validation, but stop if projected workspace usage would exceed 450 GB so at least about 50 GB remains for Nextflow work and recovery.
- Technical MAG status: `nf-core/mag 5.4.2` compatibility validation passed with `--skip_maxbin2 true`, producing non-empty MEGAHIT/SPAdes assemblies.
- Biological MAG status: CAMI2 toy mouse-gut sample 0 pilot is `PASS_WITH_LIMITATIONS`. The run produced a non-empty MEGAHIT assembly and 12 MetaBAT2 bins, resume verification completed with `NXF_OFFLINE=true`, and alignment-based label transfer assigned 55,719 of 56,892 pilot contigs. Official CAMI AMBER 2.0.7 ran successfully on the derived truth/prediction files: average purity bp 0.9371403166, average completeness bp 0.1116458674, weighted completeness bp 0.4132231252, F1 bp 0.1995217808, assigned bp 0.4488931785. The result remains limited because the truth file is derived by alignment transfer, and CheckM/GTDB-Tk were not run.
- Second MAG truth-set status: CAMI1 low-complexity is `PASS_WITH_LIMITATIONS`. `nf-core/mag 5.4.2` completed with a 97,786,024 bp MEGAHIT assembly and 27 MetaBAT2 bins. CAMI1 read-level truth labels were transferred through the assembly-read BAM: 85.6307% of assembly bp received confident truth labels, 24/27 bins had assigned truth, 21/27 bins had bp-purity >=0.90, 16 bins had bp-purity >=0.90 and >=1 Mb assigned truth bp, and weighted bp-purity was 0.994883. This is a read-label transfer proxy, not official CAMI AMBER, CheckM, GTDB-Tk, BUSCO, or CAT output.
- Defined-community MAG status: MBARC26 is `PASS_WITH_LIMITATIONS`. `nf-core/mag 5.4.2` completed on SRR3656745 Illumina paired-end reads with `--keep_phix true`, a 100,838,114 bp MEGAHIT assembly, and 37 MetaBAT2 bins; cached resume verification completed with `NXF_OFFLINE=true`. Reference-alignment proxy scoring assigned 95.0376% of assembly bp to the 26 article-derived GenBank references, detected 25/26 references in assembly, found bin evidence for 25 references, and recovered 22 references at purity >=0.90 and completeness proxy >=0.50. This is a defined-community reference-alignment proxy, not CAMI/AMBER, CheckM, GTDB-Tk, BUSCO, CAT, or MIMAG output.

## Practical Next Decision

Do not add another MAG mock-validation run by default. The current CAMI2, CAMI1, and MBARC26 evidence is enough to treat `nf-core/mag 5.4.2` as ready for bounded real-project pilot MAG recovery, with `PASS_WITH_LIMITATIONS` reporting and route-specific output assertions.

For the next real project, start with the project blueprint and shotgun taxprofiler pilot. Run MAG only when the route decision states the biological question, expected assembly/binning signal, first-run scope, and database/reference needs. Defer GTDB-Tk, CheckM, CheckM2, BUSCO, CAT, and other large MAG databases until a project explicitly needs taxonomy, completeness, contamination, lineage completeness, or contig/bin taxonomic annotation.

Current synthesis report:

```text
08_reports/mag_biological_validation/mag_route_readiness_synthesis.md
```

## Strategy

Use a staged approach:

1. Screen truth-set MAG candidates first.
2. Select one bounded candidate only after compressed input size, gold-standard availability, and expected disk use are recorded.
3. Run `nf-core/mag` with Docker and pinned release `5.4.2`.
4. Assert outputs with a MAG-specific checker before calling anything passed.
5. Then screen a bounded real-paper MAG candidate if the truth-set run is tractable.

This is deliberately stricter than simply running a random shotgun dataset. MAG recovery should be judged against expected assemblies, bins, or published MAG-quality claims.

## Candidate Registry

Candidate screening lives in:

```text
01_metadata/_mag_biological_validation/mag_candidate_registry.tsv
```

Audit it with:

```bash
python3 09_scripts/16_mag_candidate_audit.py
```

Generated reports are written to:

```text
08_reports/mag_biological_validation/
```

The initial registry records seven candidates. The two most useful first candidates are CAMI benchmark datasets because they provide objective truth sets. Large real MAG catalog papers are recorded as blocked, not as runnable workstation tests.

## Output Assertions

Use:

```bash
python3 09_scripts/17_assert_mag_reproduction.py \
  --id <candidate_or_run_id> \
  --result-dir <nf-core-mag-output-dir> \
  --claim-mode truth_set \
  --expected-assembly-min-bp <bp> \
  --expected-bin-min <n>
```

For a purely technical reference check, use `--claim-mode technical`. A technical reference check can verify that the assertion script detects assemblies, bins, QC, and provenance, but it must not be treated as biological validation.

## Selection Gate

Do not download or run a candidate until all are true:

- exact FASTQ or benchmark URLs are known;
- exact truth-set or expected-claim files are known;
- compressed input size is known;
- projected workspace use stays below 450 GB and the hard workspace cap remains 500 GB;
- author or benchmark code has been screened;
- output comparison criteria are written before execution.


## CAMI1 Low-Complexity Source Audit

CAMI1 low complexity was selected and completed as the second bounded truth-set benchmark after the CAMI2 sample-0 pilot. The source audit identified exact public CAMI files, sizes, ETags, and last-modified dates; staged artifacts and checksums are under `07_results/_mag_biological_validation/cami1_low_complexity/input/artifacts/`.

Current audit files:

```text
01_metadata/_mag_biological_validation/cami1_low_complexity_file_manifest.tsv
08_reports/mag_biological_validation/cami1_low_complexity_source_size_audit.md
```

Compressed download total is `11.069 GiB`; staged inputs are about `21.024 GiB` including the GigaDB read tar, extracted FASTQ, and CAMI truth/metadata files. Expected first-run disk is `101.024 GiB` including an 80 GiB work/output buffer. The refreshed candidate audit reports about `176.68 GiB` workspace use after staging, still below the 450 GB MAG stop gate and 500 GB cap.

Publication-standard interpretation gate:

- Use CAMI truth files and AMBER-style/official AMBER-compatible binning metrics for the primary assembly/binning claim.
- Use MIMAG/MISAG-style completeness, contamination, taxonomy, and quality labels only if CheckM/CheckM2/GTDB-Tk/BUSCO/CAT databases are deliberately selected and their disk impact is recorded.
- Do not call CAMI1 PASS until `nf-core/mag` outputs, provenance/QC, and a CAMI truth comparison are present.
- Use `--keep_phix true` for the CAMI1 run because the reads are simulated benchmark data; this avoids spending hours on an irrelevant contaminant-removal step.

Reproduction and resume-verification shape:

```bash
bash 06_runs/_mag_biological_validation/cami1_low_complexity/mag/download_artifacts_command.sh
bash 06_runs/_mag_biological_validation/cami1_low_complexity/mag/run_001_command.sh
```

The CAMI1 launch command uses `05_configs/cami1_low_complexity_high_parallel.config` as a run-specific Nextflow override. It raises Bowtie2 assembly alignment, MetaBAT2 depth summarization, and MetaBAT2 binning to 16 CPUs with 32 GB memory each, while leaving the global Docker profile conservative for other projects.
The command also sets `--skip_ale true`; ALE is a single-threaded optional assembly likelihood calculation and is not required for the CAMI1 assembly/binning truth-set validation claim.

Completed reports:

```text
08_reports/mag_biological_validation/cami1_low_complexity_mag_output_assertion.md
08_reports/mag_biological_validation/cami1_low_complexity_read_truth_summary.md
08_reports/mag_biological_validation/cami1_low_complexity_read_truth_bin_metrics.tsv
08_reports/mag_biological_validation/cami1_low_complexity_read_truth_contig_assignments.tsv
```

## MBARC26 Defined-Community Validation

MBARC26 is a completed bounded MAG validation artifact after CAMI2 and CAMI1. It is a real defined mock community from Singer et al. Scientific Data 2016 with 23 bacterial and 3 archaeal finished genomes listed in article Table 1. It is biologically useful because the expected organisms and reference GenBank nucleotide accessions are documented, but it is weaker than CAMI for bin scoring because no CAMI-format truth file was identified.

Refresh the audit and registry with:

```bash
python3 09_scripts/26_prepare_mbarc26_mag_validation.py --plan --update-registry --json
```

Current planning files:

```text
01_metadata/_mag_biological_validation/mbarc26_reference_manifest.tsv
07_results/_mag_biological_validation/mbarc26_mock_community/input/mbarc26_read_manifest.tsv
08_reports/mag_biological_validation/mbarc26_source_size_audit.md
06_runs/_mag_biological_validation/mbarc26_mock_community/mag/download_artifacts_command.sh
06_runs/_mag_biological_validation/mbarc26_mock_community/mag/run_001_command.sh
06_runs/_mag_biological_validation/mbarc26_mock_community/mag/score_alignment_truth_command.sh
05_configs/mbarc26_high_parallel.config
```

Reproduction and resume-verification shape:

```bash
bash 06_runs/_mag_biological_validation/mbarc26_mock_community/mag/download_artifacts_command.sh
bash 06_runs/_mag_biological_validation/mbarc26_mock_community/mag/run_001_command.sh
NXF_OFFLINE=true bash 06_runs/_mag_biological_validation/mbarc26_mock_community/mag/run_001_command.sh
bash 06_runs/_mag_biological_validation/mbarc26_mock_community/mag/score_alignment_truth_command.sh
```

Interpretation gate:

- Primary run uses SRR3656745 paired Illumina reads only. Do not mix in SRR6392275 sequin-spike data. Keep SRR3656744 PacBio for a separate optional hybrid run. This bounded first pass uses `--keep_phix true`; rerun PhiX filtering separately if QC shows PhiX contamination affects interpretation.
- Score completed assemblies and bins with `09_scripts/27_score_mbarc26_alignment_truth.py` or `06_runs/_mag_biological_validation/mbarc26_mock_community/mag/score_alignment_truth_command.sh`. Report assigned contig bp, expected-organism detection, dominant reference per bin, bin bp-purity, and reference-recovery proxy.
- Do not call MBARC26 scoring formal CAMI/AMBER, MIMAG, CheckM, GTDB-Tk, BUSCO, or CAT validation.
- The first run sets `--keep_phix true` for this bounded first pass to avoid a multi-hour PhiX-removal bottleneck; PhiX filtering can be rerun separately if QC requires it, uses MEGAHIT plus MetaBAT2, and defers GTDB-Tk, BUSCO, CheckM, CheckM2, CAT, MaxBin2, extra binners, Prokka, and official AMBER.

Completed reports:

```text
08_reports/mag_biological_validation/mbarc26_mock_community_mag_output_assertion.md
08_reports/mag_biological_validation/mbarc26_mock_community_alignment_truth_scoring.md
08_reports/mag_biological_validation/mbarc26_mock_community_alignment_truth_scoring_bins.tsv
08_reports/mag_biological_validation/mbarc26_mock_community_alignment_truth_scoring_references.tsv
08_reports/mag_biological_validation/mbarc26_mock_community_alignment_truth_scoring_contig_assignments.tsv
```

## CAMI2 Preparation Helpers

Use the dedicated artifact helper before any CAMI2 MAG execution:

```bash
python3 09_scripts/18_prepare_cami_mag_validation.py --plan --update-registry
python3 09_scripts/18_prepare_cami_mag_validation.py --download-artifacts --update-registry
```

Then use the raw-read helper to record exact FRL read-archive URLs, download a bounded subset, extract the FASTQs, and write the `nf-core/mag` samplesheet:

```bash
python3 09_scripts/19_prepare_cami2_raw_mag_run.py --plan --samples 0,1,2,5,6,7,8,9 --update-registry
python3 09_scripts/19_prepare_cami2_raw_mag_run.py --download-reads --download-workers 3 --extract-reads --write-samplesheet --samples 0,1,2,5,6,7,8,9 --update-registry
```

The default sample subset is CAMI2 short-read samples 0,1,2,5,6,7,8,9: these are the available FRL read archives within the public reference-assembly range. The helper keeps archives and extracted FASTQs under `07_results/_mag_biological_validation/cami2_toy_mouse_gut/input/`, writes checksums, and refuses requested actions that would project workspace use above 450 GB.

## Run Shape

After the raw helper writes run commands, start with the one-sample pilot for fastest biological validation:

```bash
bash 06_runs/_mag_biological_validation/cami2_toy_mouse_gut/mag/run_001_pilot_sample0_command.sh
NXF_OFFLINE=true bash 06_runs/_mag_biological_validation/cami2_toy_mouse_gut/mag/run_001_pilot_sample0_command.sh
```

The second command verifies `-resume` from cached assets and avoids transient remote nf-core custom-config failures. After reviewing the pilot, use `06_runs/_mag_biological_validation/cami2_toy_mouse_gut/mag/run_001_command.sh` for the full staged subset if disk and biological goals justify it. Its command shape is:

```bash
bash 09_scripts/run_mag.sh \
  --samplesheet 02_samplesheets/_mag_biological_validation/cami2_toy_mouse_gut/mag_samplesheet.csv \
  --outdir 07_results/_mag_biological_validation/cami2_toy_mouse_gut/mag/run_001 \
  --pipeline-version 5.4.2 \
  -- --single_end true --skip_maxbin2 true --skip_gtdbtk true --run_busco false --run_checkm false --run_checkm2 false
```

The first run is assembly/binning-focused. GTDB-Tk, BUSCO, CheckM, CheckM2, and CAT databases are deferred to avoid large database downloads before they are biologically justified. The `--skip_maxbin2 true` compatibility flag is allowed because the local technical validation documented a known ignored MaxBin2 failure in the pinned release. Record these limitations in the run report.

## Current Truth-Scoring Report

Score the completed CAMI2 sample 0 pilot with:

```bash
python3 09_scripts/20_score_cami2_mag_truth.py --download-reference-contigs --update-registry --json
```

Current report files:

```text
08_reports/mag_biological_validation/cami2_toy_mouse_gut_truth_scoring.md
08_reports/mag_biological_validation/cami2_toy_mouse_gut_truth_scoring.json
08_reports/mag_biological_validation/cami2_toy_mouse_gut_truth_scoring_pilot_bins.tsv
```

The report is useful because it confirms the pilot is a real biological CAMI2 MAG-route execution and compares assembly size/contiguity to a CAMI reference assembly. It is limited because exact-ID direct bin truth scoring cannot be computed from contig names alone.

## Current Alignment-Based Scoring Report

Score the completed CAMI2 sample 0 pilot by aligning pilot contigs to CAMI2 sample-0 GSA contigs and transferring labels with:

```bash
python3 09_scripts/21_score_cami2_alignment_truth.py --update-registry --json
```

Current report files:

```text
08_reports/mag_biological_validation/cami2_toy_mouse_gut_alignment_truth_scoring.md
08_reports/mag_biological_validation/cami2_toy_mouse_gut_alignment_truth_scoring.json
08_reports/mag_biological_validation/cami2_toy_mouse_gut_alignment_truth_scoring_bins.tsv
08_reports/mag_biological_validation/cami2_toy_mouse_gut_alignment_truth_scoring_contig_assignments.tsv
```

This report provides direct alignment-based biological scoring for the sample-0 pilot. It assigned 98.86% of pilot assembly bp to confident genome labels, labeled all 12 MetaBAT2 bins, found 11 interpretable bins, and identified six bins with purity >= 0.90 and at least 1 Mb labeled. Treat these as proxy metrics, not formal CAMI/AMBER scores or CheckM completeness/contamination.

## Current AMBER-Style Summary

Create AMBER-ready CAMI binning files and AMBER-style purity/completeness/F1 summaries with:

```bash
python3 09_scripts/22_cami2_amber_style_summary.py --update-registry --json
```

Current report files:

```text
08_reports/mag_biological_validation/cami2_toy_mouse_gut_amber_style_summary.md
08_reports/mag_biological_validation/cami2_toy_mouse_gut_amber_style_summary.json
08_reports/mag_biological_validation/cami2_toy_mouse_gut_amber_style_bin_metrics.tsv
08_reports/mag_biological_validation/cami2_toy_mouse_gut_amber_style_genome_metrics.tsv
08_reports/mag_biological_validation/cami2_toy_mouse_gut_amber_style_truth_pilot_assigned.binning
08_reports/mag_biological_validation/cami2_toy_mouse_gut_amber_style_prediction_metabat2_assigned.binning
```

The AMBER-style summary is retained as an inspectable workspace calculation. Official CAMI AMBER output is now available too.

## Current Official CAMI AMBER Report

Official AMBER was staged in a compatible environment:

```text
04_workflows/amber_env_py311
05_configs/amber_env_py311.yml
05_configs/amber_env_py311_packages.txt
```

Run command shape:

```bash
CONDA_PKGS_DIRS=04_workflows/conda_pkgs \
  mamba run -p 04_workflows/amber_env_py311 amber.py \
  -g 08_reports/mag_biological_validation/cami2_toy_mouse_gut_amber_style_truth_pilot_assigned.binning \
  -l nfcore_mag_metabat2 \
  -o 08_reports/mag_biological_validation/official_amber/cami2_sample0_metabat2_py311 \
  --stdout \
  08_reports/mag_biological_validation/cami2_toy_mouse_gut_amber_style_prediction_metabat2_assigned.binning
```

Current official AMBER report files:

```text
08_reports/mag_biological_validation/official_amber/cami2_sample0_metabat2_py311/index.html
08_reports/mag_biological_validation/official_amber/cami2_sample0_metabat2_py311/results.tsv
08_reports/mag_biological_validation/official_amber/cami2_sample0_metabat2_py311/workspace_official_amber_summary.md
08_reports/mag_biological_validation/official_amber/cami2_sample0_metabat2_py311/workspace_official_amber_summary.json
```

Use `amber_env_py311`. The first environment `04_workflows/amber_env` is retained for provenance but is plot-incompatible because AMBER 2.0.7 uses an older Matplotlib boxplot API and that environment solved to Matplotlib 3.11.

## What Counts As Ready

MAG biological validation is not ready until at least one bounded candidate has:

- a documented truth set or published MAG claim;
- a completed `nf-core/mag` run;
- non-empty assembly FASTA output;
- bin/MAG outputs or a documented reason bins are not expected;
- QC/provenance output;
- a comparison report from `09_scripts/17_assert_mag_reproduction.py`;
- an honest `PASS`, `PASS_WITH_LIMITATIONS`, `FAIL`, or `BLOCKED` status.

Do not describe the workspace as broadly MAG-ready based only on technical nf-core examples.

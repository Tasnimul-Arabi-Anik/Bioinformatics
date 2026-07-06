# Ten-Publication Reproduction Goal

This workspace should earn metagenomics readiness through repeated, honest reproductions, not by running a single attractive dataset.

## Scope

The active goal is to attempt at least 10 peer-reviewed microbiome or metagenomics publication reproductions. A reproduction attempt can be a complete run, a controlled mock-community reproduction, or a documented blocked/deferred candidate when the paper is biologically useful but metadata, size, or database requirements prevent a safe run.

The registry is:

```text
01_metadata/_publication_reproduction/publication_reproduction_registry.tsv
```

The registry is not a download manifest. It is a decision record that tells future sessions which papers are already done, which are runnable, and what biological claim or figure should be reproduced.

## Current Count

Refresh the registry before changing these claims:

```bash
python3 09_scripts/11_publication_reproduction_registry.py --json
```

As of the 2026-07-01 registry audit:

- Publication records in registry: 15
- Completed records: 13 `PASS_WITH_LIMITATIONS`
- Additional runnable records: 1
- Blocked records: 1
- Author-code screening complete for all 15 records: 1 `CODE_AVAILABLE`, 2 `DOC_ONLY`, and 12 `NO_CODE_FOUND`.

The ten-publication count goal is satisfied, but this does not prove broad readiness for every route. The completed set now includes controlled mock benchmarks, multiple real amplicon manuscript reproductions, one real shotgun taxprofiler reproduction with limitations, and one focused funcscan AMR-positive-control reproduction. Keep route-specific limitations attached to any readiness claim.

Current generated summary:

```text
08_reports/publication_reproduction/publication_reproduction_registry_summary.md
```

## Required Decision Gates

Before running a new publication candidate:

1. Confirm the biological question is meaningful.
2. Confirm public raw-read accessions and estimated size.
3. Confirm sample metadata maps to the paper's groups.
4. Identify the exact figure or table to regenerate.
5. Choose the smallest workflow that answers the claim.
6. Confirm the workspace remains below 500 GB.
7. Record tool/database choices and limitations before interpreting biology.
8. Screen for author-provided code, notebooks, workflow docs, and supplementary scripts before writing new downstream code.
9. Record the code URL, commit/tag, license status, and reuse decision.

Do not run MAG recovery, funcscan, or large shotgun analyses just to increase the count. A route must be justified by the paper's question.

## Reusable Tools

Existing reusable tools:

```bash
python3 09_scripts/07_paper_reproduction_audit.py
python3 09_scripts/08_prepare_paper_reproduction.py --id <id> --download
python3 09_scripts/09_assert_paper_reproduction.py --id <id>
python3 09_scripts/07_compare_real_manuscript_amplicon.py --help
python3 09_scripts/10_plot_amplicon_reproduction.py --help
python3 09_scripts/12_prepare_ena_amplicon_reproduction.py --help
```

Use `07_compare_real_manuscript_amplicon.py` for manuscript directional-claim checks after an nf-core/ampliseq run. Use `10_plot_amplicon_reproduction.py` to generate standard figures from those comparison outputs:

- `alpha_diversity_shannon.png/svg`
- `top_genera_heatmap.png/svg` and, when rank-level outputs exist, `top_phylum_heatmap.png/svg` and `top_family_heatmap.png/svg`
- `claim_check_status.png/svg`

## Author Code Screening

Before adding new analysis scripts, search for author-provided code and workflow notes. Record the screening result in `publication_reproduction_registry.tsv` and project audit files. Use `docs/publication_code_screening.md` as the durable checklist. Documentation-only repositories should inform parameter choices but should not be treated as executable reproduction code.

Current summary files:

```text
08_reports/publication_reproduction/author_code_screening_summary.md
08_reports/publication_reproduction/author_code_screening_summary.tsv
docs/external_code_and_tool_reuse.md
```

For the current registry, only the DADA2 method record has reusable public method code. The rosacea paper has a documentation-only workflow repository. The other real-paper candidates do not expose reusable author scripts or notebooks in public article, supplement, repository, or exact accession searches.

## Figure Standard

For each real-paper reproduction, the minimum figure set is:

- alpha diversity by group when relevant;
- top genus or taxon abundance by group;
- a claim-status summary showing match versus mismatch;
- a written interpretation that separates technical success from biological reproduction.

Beta-diversity ordination, differential abundance, MAG quality plots, or functional gene summaries should be added only when the paper's claim requires them and the workflow output supports the interpretation.

## Next Execution Order

Recommended next work, if extending beyond the satisfied ten-record goal:

1. Route-gap candidates: prioritize a clean real-paper shotgun, MAG, or environmental functional metagenomics reproduction only after exact metadata, database needs, source size, reuse terms, and expected claim are documented.
2. `bmc_cpe_hospital_egypt_2026`: current `BLOCKED` candidate. Do not run until a reliable CPE-positive/CPE-negative sample map is obtained; do not infer resistance genes from 16S outputs.
3. `bmc_biofilm_waterlines_2026`: completed as `PASS_WITH_LIMITATIONS` on 2026-07-05. Do not rerun by default; revisit only for a named upgrade target such as exact metabarcoding primers, original taxonomy reference, or a source-water/disinfection comparison.

Do not extend the registry by adding another similar 16S example just to increase the count. Avoid the large 261 GB phage-treatment WGS candidate found during screening until a specific functional/shotgun question justifies it and disk/database needs are reviewed.

## 2026-07-04 Publication-Grounded Expansion Update

The follow-on goal is tracked in:

```text
docs/publication_grounded_reproduction_expansion_goal.md
```

Use that goal before adding or rerunning publication records. The required posture is:

- Do not rerun completed records by default.
- Prefer route gaps over another similar amplicon paper.
- Treat `bmc_biofilm_waterlines_2026` as a completed bounded amplicon record, not the current runnable candidate.
- Keep `bmc_cpe_hospital_egypt_2026` blocked until group/status mapping is reliable.
- Add databases, tools, or pipelines only when the selected published claim biologically requires them and source/version/size/reuse/limitations are documented.

## Readiness Claim

The workspace can be called ready only for routes that have passed both technical and biological checks, and only with the documented limitations:

- Amplicon route: technically operational and biologically exercised by mock communities plus multiple real-paper runs with limitations.
- Shotgun taxonomic profiling: technically and mock-community exercised, with one bounded real-paper shotgun taxprofiler reproduction using a compatibility pin and database limitations.
- MAG recovery: technically operational and biologically exercised by CAMI2, CAMI1, and MBARC26 validation artifacts, but not yet reproduced from a natural real-paper MAG study.
- Functional screening: technically operational and publication-linked for a focused AMRFinderPlus positive-control plasmid sequence; environmental functional metagenomics remains unvalidated.

Do not collapse these into a single generic "metagenomics ready" claim.

## 2026-06-28 Route-Gap Update

A new bounded functional-screening record was added:

- `lancet_mcr1_phnshp45_2016`: published pHNSHP45 plasmid sequence `KP347127.1` from the original MCR-1 paper. `nf-core/funcscan 3.0.0` with AMRFinderPlus detected `mcr-1.1` at 100% identity and 100% coverage, matching the expected colistin-resistance claim.

Readiness implication:

- Functional AMR screening: now has a small publication-linked positive-control reproduction for contig/plasmid FASTA input.
- Environmental functional metagenomics: still not biologically reproduced.
- MAG recovery: still not biologically reproduced from a real paper.

Do not use the pHNSHP45 result as evidence that the workspace can recover MAGs, quantify resistomes from shotgun reads, or interpret environmental AMR abundance. It only validates the focused funcscan/AMRFinderPlus route on a known positive sequence.

## 2026-06-28 MAG Biological Readiness Goal

MAG recovery is now tracked through a dedicated candidate registry:

```text
01_metadata/_mag_biological_validation/mag_candidate_registry.tsv
```

Audit it with:

```bash
python3 09_scripts/16_mag_candidate_audit.py
```

The next route-readiness target is a staged MAG validation:

1. Screen truth-set benchmarks such as CAMI before natural real-paper datasets.
2. Confirm exact download size, gold-standard files, author or benchmark code, reuse terms, and expected disk use.
3. Run one bounded `nf-core/mag 5.4.2` candidate only after the audit passes.
4. Assert the output with `09_scripts/17_assert_mag_reproduction.py`.

2026-07-04 update: bounded MAG biological validation artifacts now exist for CAMI2, CAMI1 low-complexity, and MBARC26, all with limitations recorded in the MAG reports and candidate registry. GTDB-Tk R232, CheckM2 v1.1.0, broad BUSCO ODB12 lineages, and linked CheckM1 are staged or linked under `/mnt/storage/db` for selected MAG work, but these validation artifacts still do not replace a natural real-paper MAG reproduction or justify selecting, updating, or interpreting GTDB-Tk, CheckM, BUSCO, CAT, or other large databases without a project-specific question.

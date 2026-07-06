# Publication-Grounded Reproduction Expansion Goal

Status: `ACTIVE_PUBLICATION_GROUNDED_EXPANSION`

This goal starts after the general workspace build-out and operational readiness goals. The ten-publication count is already satisfied, so the next work is not to add more papers for volume. The next work is to strengthen route-specific biological evidence from published datasets without repeating completed records.

## Operating Rule

Do not rerun completed publication records by default. A completed record may be rerun only when the rerun has a named upgrade target, such as exact-database reproduction, resume verification, a corrected metadata mapping, or a new bounded figure/claim that is not already covered by existing reports.

Before adding a paper, run:

```bash
python3 09_scripts/11_publication_reproduction_registry.py --json
python3 09_scripts/07_paper_reproduction_audit.py --json
bash 09_scripts/35_refresh_workspace_state.sh
```

Then check for the publication ID under:

```text
01_metadata/_publication_reproduction/
06_runs/_publication_reproduction/
07_results/_publication_reproduction/
08_reports/publication_reproduction/
```

If any completed artifacts already answer the selected claim, stop or choose a different claim.

## Current Evidence

As of the latest registry refresh on 2026-07-05:

- Publication records: `19`
- Completed records: `17` with `PASS_WITH_LIMITATIONS`
- Runnable records: `0`
- Blocked records: `1`
- Needs-triage source-screened records: `1`
- Current runnable non-duplicate record: none selected
- Latest continuation screen: `08_reports/publication_reproduction/next_candidate_screen_20260705.md` with structured triage in `01_metadata/_publication_reproduction/next_candidate_screen_20260705.tsv`. It evaluated Lake Cajititlan all-30, bMicrobiome exact Kraken2 database, Kamchatka functional/phylogenetic upgrades, Nature Communications 2025 Argo, and Nature Microbiology 2025 tick MAGs. No candidate was promoted to `RUNNABLE`; do not repeat those screens without new source evidence or a narrower selected claim.
- Latest compact short-read screen: `08_reports/publication_reproduction/compact_shortread_candidate_screen_20260705.md` with structured triage in `01_metadata/_publication_reproduction/compact_shortread_candidate_screen_20260705.tsv`. It selected `sci_rep_one_health_metagenome_2025` as a `NEEDS_TRIAGE` compact real shotgun candidate from Scientific Reports 2025 (`DOI 10.1038/s41598-025-90777-8`, BioProject `PRJNA881338`): `21` paired metagenomic MiSeq runs, `6.864 GiB` compressed, direct ENA FASTQ URLs, and a bounded phylum-level human/poultry/environment source-pattern claim. Do not download yet; first decide whether to add opt-in `library_strategy=OTHER` and MetaPhlAn command support to the ENA shotgun prep helper or prepare a manually reviewed samplesheet with existing wrappers. PLOS classifier-integration 2026 was deferred at `1198.1 GiB` compressed, and Microbiome Iceman 2026 was deferred because its compact WGS subset is a MAG/ancient-microbiome claim, not a simple taxprofiler first pass.
- Smaller paper-reproduction manifest records `dada2_mock12`, `kozich_mock17`, and `gohl_mock20` are reconciled as `pass` because each already has a `PASS_WITH_LIMITATIONS` assertion and summary under `08_reports/paper_reproduction/`. They are controlled mock-community route checks, not new runnable publication candidates, and should not be rerun without a named upgrade target.
- `animal_microbiome_rabbit_coprophagy_2025` now has both its completed 16S record and the named ITS BioProject `PRJNA1242772` upgrade completed as `PASS_WITH_LIMITATIONS`. The ITS upgrade used `nf-core/ampliseq 2.17.0`, UNITE-fungi 10.0 cached under `/mnt/storage/db/ampliseq/ref_taxonomy_cache`, and six public single-end ITS runs. Output assertion was `PASS`; directional ITS comparison was `PASS_WITH_LIMITATIONS` with `4/4` matches: lower Shannon in coprophagy prevention, Basidiomycota and Mortierellomycota absent in coprophagy prevention, and Bray-Curtis group separation. Ascomycota and Cyniclomyces dominated both groups. Do not rerun 16S or ITS by default.
- `bmc_biofilm_waterlines_2026` completed as `PASS_WITH_LIMITATIONS` on `2026-07-05`. It has staged ENA inputs, SHA-256 checksums, a metadata audit, a database decision manifest, an explicit `nf-core/ampliseq 2.17.0` Greengenes2 modern-taxonomy command, output assertion JSON, and bounded broiler-versus-pig directional comparison. Do not rerun it unless exact metabarcoding primers, the original taxonomy reference, or a new source-water/disinfection comparison target becomes available.
- `bmc_abx_cbm_colitis_2024` sample-label audit completed on `2026-07-05` as `COMPLETE_WITH_LIMITATION`. Article supplements, NCBI SRA RunInfo, BioSample XML, and local ENA metadata do not support swapping DSS and ABX+DSS labels. Keep public archive labels, keep the record as `PASS_WITH_LIMITATIONS`, and do not repeat the audit unless an author sample key, corrected archive metadata, or original OTU/code artifact becomes available.
- Completed real shotgun record: `bmicrobiome_brain_health_2026`, with limitations. It now has the primary PlusPF-16 Kraken2/Bracken compatibility run, a completed MetaPhlAn Jan 2025 marker-profiler add-on on the 29 direct ENA FASTQ runs, and a completed all-39 SRA conversion Kraken2/Bracken upgrade. The exact paper Kraken2 standard database target was source-confirmed but is not staged: the article reports Kraken2 `v2.1.2` with a standard database built on `2025-11-21`, while the checked public AWS index did not expose an exact `2025-11-21` standard prebuilt archive. Do not rerun it unless a separate exact database build-feasibility plan or a separate selected claim is approved.
- Completed focused funcscan records: `lancet_mcr1_phnshp45_2016` plasmid-positive control, `msphere_kpc_clinical_metagenome_2019` clinical metagenome assembly-to-AMR route, and `lake_cajititlan_arg_2024` environmental ARG pilot, all with limitations. The mSphere record has both AMRFinderPlus and ABRicate `ncbi` evidence for the bounded `blaKPC-2` claim. The Lake Cajititlan record has `nf-core/mag 5.4.2` assembly-only plus `nf-core/funcscan 3.0.0` ABRicate/CARD evidence for a bounded `CEA3_SEP` ARG signal, and a completed secondary ABRicate/ResFinder method-context screen.
- Completed environmental ARG pilot: `lake_cajititlan_arg_2024` from Science of The Total Environment 2024 (`DOI 10.1016/j.scitotenv.2024.172216`, BioProject `PRJNA851822`) is now `PASS_WITH_LIMITATIONS`, not a runnable candidate. The completed scope is the `CEA3_SEP` sample/replica pair (`SRR19786831`, `SRR19786832`) at `4.953` GiB compressed, not all 30 paired WGS freshwater metagenome runs totaling `91.412` GiB compressed. The ABRicate/CARD pilot produced `97` CARD hits across `48` unique gene symbols. The secondary ABRicate/ResFinder screen produced `16` hits across `10` unique gene symbols. Do not run the full 30-sample assembly, ARG-ANNOT, or NCBI add-ons by default.
- MAG has CAMI2, CAMI1, MBARC26, and the Kamchatka Scientific Reports 2019 natural-paper record as bounded validation/reproduction artifacts. The Kamchatka record now has both Arkashin and Zavarzin WGS MAG pilots completed as `PASS_WITH_LIMITATIONS`; both pools also have GTDB-Tk R232 taxonomy add-ons, a bounded article Table 2/3 taxonomy-claim comparison, and author Figshare notebooks downloaded, checksum-verified, and inspected without execution. Do not rerun it without a named upgrade target.

## Current Completed Environmental ARG Funcscan Record

`lake_cajititlan_arg_2024` completed a bounded CEA3_SEP station-month pilot from SRA BioProject `PRJNA851822`. The selected claim was recovery of an environmental CARD ARG signal from assembled Lake Cajititlan freshwater metagenome reads, without attempting the full paper-wide `475` ARG count or reservoir analysis.

Completed artifacts:

```text
01_metadata/_publication_reproduction/lake_cajititlan_arg_2024/database_decision_manifest.tsv
01_metadata/_publication_reproduction/lake_cajititlan_arg_2024/preparation_provenance.json
07_results/_publication_reproduction/lake_cajititlan_arg_2024/input_sha256.tsv
02_samplesheets/_publication_reproduction/lake_cajititlan_arg_2024/mag_samplesheet.csv
02_samplesheets/_publication_reproduction/lake_cajititlan_arg_2024/funcscan_samplesheet.csv
06_runs/_publication_reproduction/lake_cajititlan_arg_2024/download_cea3_sep_inputs_command.sh
06_runs/_publication_reproduction/lake_cajititlan_arg_2024/mag/run_001_cea3_sep_assembly_command.sh
06_runs/_publication_reproduction/lake_cajititlan_arg_2024/funcscan/run_001_abricate_card_command.sh
06_runs/_publication_reproduction/lake_cajititlan_arg_2024/funcscan/run_002_abricate_resfinder_command.sh
07_results/_publication_reproduction/lake_cajititlan_arg_2024/mag/run_001_cea3_sep_assembly
07_results/_publication_reproduction/lake_cajititlan_arg_2024/funcscan/run_001_abricate_card
07_results/_publication_reproduction/lake_cajititlan_arg_2024/funcscan/run_002_abricate_resfinder
08_reports/publication_reproduction/lake_cajititlan_arg_2024/run_001_cea3_sep_abricate_card_report.md
08_reports/publication_reproduction/lake_cajititlan_arg_2024/funcscan_run_001_abricate_card_summary.json
08_reports/publication_reproduction/lake_cajititlan_arg_2024/run_002_abricate_resfinder_report.md
08_reports/publication_reproduction/lake_cajititlan_arg_2024/funcscan_run_002_abricate_resfinder_summary/summary.json
```

Measured run_001 output:

- MAG assembly assertion: `PASS_WITH_LIMITATIONS`, biological status `NOT_BIOLOGICAL`
- Assembly: `1,038,284,798` bp across `1,505,037` contigs from two MEGAHIT assemblies
- Funcscan output assertion: `PASS`
- ABRicate/CARD hits: `97` total across `48` unique gene symbols
- Secondary ABRicate/ResFinder output assertion: `PASS`
- ABRicate/ResFinder hits: `16` total across `10` unique gene symbols
- Top drug-class labels: `fluoroquinolone` 43, `phenicol` 40, `tetracycline` 31, `macrolide` 28, `disinfecting_agents_and_antiseptics` 26, `penicillin_beta-lactam` 24, `aminoglycoside` 24, `cephalosporin` 23, `diaminopyrimidine` 22, `carbapenem` 19

Do not rerun or scale this record by default. ResFinder method context is already complete. Remaining named upgrade targets are all-30-run abundance/prevalence analysis, exact manuscript-era CARD/ABRicate database reconstruction, taxonomy-aware ARG-reservoir attribution, or a specifically justified ARG-ANNOT/NCBI method-context screen. Pseudomonas/Stenotrophomonas-related rows in the current pilot are CARD text matches only, not taxonomy-aware reservoir evidence.

## Current Completed Clinical Metagenome Funcscan Record

`msphere_kpc_clinical_metagenome_2019` completed a bounded patient A clinical metagenome route from ENA BioProject `PRJEB23689`. The selected claim was recovery of the paper's `blaKPC` AMR signal from assembled metagenomic contigs. The first pass used run `ERR2216069`, `nf-core/mag 5.4.2` MEGAHIT assembly-only, and `nf-core/funcscan 3.0.0` AMRFinderPlus database `2025-07-16.1`. A second add-on now uses `nf-core/funcscan 3.0.0` ABRicate `ncbi` screening against the same assembly.

Completed artifacts:

```text
01_metadata/_publication_reproduction/msphere_kpc_clinical_metagenome_2019/metadata_audit.md
01_metadata/_publication_reproduction/msphere_kpc_clinical_metagenome_2019/author_code_screening.md
01_metadata/_publication_reproduction/msphere_kpc_clinical_metagenome_2019/database_decision_manifest.tsv
07_results/_publication_reproduction/msphere_kpc_clinical_metagenome_2019/input_sha256.tsv
07_results/_publication_reproduction/msphere_kpc_clinical_metagenome_2019/mag/run_001_assembly_fastqc_raw_ignore
07_results/_publication_reproduction/msphere_kpc_clinical_metagenome_2019/funcscan/run_001_amrfinderplus
07_results/_publication_reproduction/msphere_kpc_clinical_metagenome_2019/funcscan/run_002_abricate_ncbi
08_reports/publication_reproduction/msphere_kpc_clinical_metagenome_2019/run_001_technical_report.md
08_reports/publication_reproduction/msphere_kpc_clinical_metagenome_2019/run_002_abricate_ncbi_report.md
08_reports/publication_reproduction/msphere_kpc_clinical_metagenome_2019/comparison_funcscan_amrfinderplus_run_001/comparison_summary.md
08_reports/publication_reproduction/msphere_kpc_clinical_metagenome_2019/comparison_funcscan_abricate_ncbi_run_002/comparison_summary.md
```

Measured run_001 output:

- MAG compatibility assembly assertion: `PASS_WITH_LIMITATIONS`
- Assembly: `64,220,458` bp across `36,598` contigs; QUAST `13,530` contigs >=1 kb
- Funcscan output assertion: `PASS`
- AMRFinderPlus claim comparison: `PASS_WITH_LIMITATIONS`; `blaKPC-2` detected at `100.00` identity and `100.00` coverage, class `BETA-LACTAM`
- ABRicate `ncbi` add-on assertion: `PASS`
- ABRicate `ncbi` add-on comparison: `PASS_WITH_LIMITATIONS`; `blaKPC-2` detected at `100.00` identity and `100.00` coverage, class `CARBAPENEM`; `22` total ABRicate `ncbi` hits

The primary MAG command failed because raw FastQC 0.12.1 could not parse one mate-2 record. The completed compatibility command ignored only `FASTQC_RAW`; fastp, trimmed FastQC, MEGAHIT, QUAST, Prodigal, MultiQC, AMRFinderPlus, ABRicate, and HAMRONization completed across the retained runs. Do not rerun this record by default. Named upgrade targets that could justify work are exact IDBA-UD assembly, confirmed manuscript-era ABRicate/NCBI AMR database reconstruction, host-removal reconstruction, plasmid-context analysis, MLST, CGView, or transmission inference. Patient B full positive/negative comparison was screened on 2026-07-05 and is currently blocked because public ENA evidence exposes only the article-named culture-negative `AUSMDU00016469` swab; `AUSMDU00016470` positive-swab FASTQs were not found. The explicitly selected negative-only `AUSMDU00016469` control is completed as `PASS_WITH_LIMITATIONS`: submitted files are FASTA-like despite `.fq.gz` names, completed MAG compatibility assembly produced `322,385,435` bp across `203,969` contigs, and AMRFinderPlus plus ABRicate `ncbi` both matched the expected absence of `blaKPC-2`. Use `08_reports/publication_reproduction/msphere_kpc_clinical_metagenome_2019_patient_b_negative/patient_b_negative_control_report.md` before any further work.

## Current Completed Real Shotgun Taxprofiler Record

`bmicrobiome_brain_health_2026` completed a bounded real shotgun taxonomic-profiling reproduction from BioProject `PRJNA1475489`. The selected claim was the paper's high-level stool phylum composition and weak healthy-control versus mild-cognitive-impairment separation. The primary record uses `29` direct ENA paired FASTQ runs; the run_003 upgrade converts the remaining `10` public SRA-only runs and reruns the same Kraken2/Bracken route on all `39` public stool WGS runs.

Completed primary artifacts:

```text
01_metadata/_publication_reproduction/bmicrobiome_brain_health_2026/metadata_audit.md
01_metadata/_publication_reproduction/bmicrobiome_brain_health_2026/database_decision_manifest.tsv
06_runs/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler/run_001_compat_taxprofiler_2.0.0_command.sh
07_results/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler/run_001_compat_taxprofiler_2.0.0
08_reports/publication_reproduction/bmicrobiome_brain_health_2026/interpretation.md
08_reports/publication_reproduction/bmicrobiome_brain_health_2026/comparison_taxprofiler_compat_2.0.0/comparison_summary.md
```

The primary compatibility run used `nf-core/taxprofiler 2.0.0` with PlusPF-16 Kraken2/Bracken because the primary 2.0.1 pin was blocked by unavailable `nf-schema@2.7.2`. It matched the bounded claim with `4/4` expected phylum alias groups observed, Bray-Curtis `between_minus_within=-0.0101481`, and mean Kraken2 unclassified fraction `0.431228`.

Completed MetaPhlAn Jan 2025 add-on artifacts:

```text
06_runs/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler/run_002_metaphlan_mpa_vjan25_command.sh
06_runs/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler/compare_run_002_metaphlan_mpa_vjan25_command.sh
07_results/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler/run_002_metaphlan_mpa_vjan25
08_reports/publication_reproduction/bmicrobiome_brain_health_2026/run_002_metaphlan_mpa_vjan25_validation_check.json
08_reports/publication_reproduction/bmicrobiome_brain_health_2026/comparison_taxprofiler_metaphlan_mpa_vjan25_run_002/comparison_summary.md
08_reports/publication_reproduction/bmicrobiome_brain_health_2026/run_002_metaphlan_mpa_vjan25_report.md
```

The add-on used `nf-core/taxprofiler 2.0.0`, Docker, and staged MetaPhlAn `mpa_vJan25_CHOCOPhlAnSGB_202503` under `/mnt/storage/db`. It completed on 2026-07-05 with `29` non-empty profiles, `30` succeeded tasks, `87` cached tasks, and `PASS_WITH_LIMITATIONS` biological comparison: `4/4` expected phylum alias groups observed and Bray-Curtis `between_minus_within=0.000531725`. The unclassified-read claim is `NOT_APPLICABLE` for MetaPhlAn profiles.

Completed all-39 SRA conversion upgrade artifacts:

```text
06_runs/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler/prepare_sra_only_fastqs_command.sh
06_runs/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler/run_003_all39_sra_lite_kraken2_command.sh
06_runs/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler/compare_run_003_all39_sra_lite_kraken2_command.sh
01_metadata/_publication_reproduction/bmicrobiome_brain_health_2026/sra_only_runinfo.tsv
01_metadata/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler_metadata_all39_sra_lite.tsv
02_samplesheets/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler_samplesheet_all39_sra_lite.csv
07_results/_publication_reproduction/bmicrobiome_brain_health_2026/taxprofiler/run_003_all39_sra_lite_kraken2
08_reports/publication_reproduction/bmicrobiome_brain_health_2026/run_003_all39_sra_lite_validation_check.json
08_reports/publication_reproduction/bmicrobiome_brain_health_2026/comparison_taxprofiler_all39_sra_lite_run_003/comparison_summary.md
08_reports/publication_reproduction/bmicrobiome_brain_health_2026/run_003_all39_sra_lite_kraken2_report.md
```

The all-39 upgrade used workspace-local SRA Toolkit `3.4.1` to convert the 10 public SRA-only runs, then ran `nf-core/taxprofiler 2.0.0` with the same PlusPF-16 database. It completed on 2026-07-05 with `39` non-empty Kraken2 report files, `61` succeeded tasks, `174` cached tasks, and `PASS_WITH_LIMITATIONS` biological comparison: `4/4` expected phylum alias groups observed, Bray-Curtis `between_minus_within=-0.00790555`, and mean Kraken2 unclassified fraction `0.411892`.

This record now exercises read-assignment, marker-profiler, and all-public-run input-completeness checks on real publication shotgun data. Do not rerun it by default. The exact paper Kraken2 standard database target is source-confirmed but not staged and requires a separate build-feasibility plan before any run; otherwise only a separate selected claim from the same paper would justify more work.

## Current Completed Natural MAG Record

`srep_kamchatka_thermal_mags_2019` completed a bounded natural MAG paper route gap from BioProject `PRJNA419931`. The first pass used Arkashin WGS run `SRR6344961`; the named Zavarzin WGS upgrade then used run `SRR6344962`. The selected claim was non-empty assembly plus recovered bins with CheckM2 quality output for each WGS pool, with modern GTDB-Tk R232 taxonomy add-ons for both pools, a bounded article Table 2/3 taxonomy-claim comparison, and a completed author-notebook workflow inspection. It was not a full reproduction of the paper's 36 MAGs or its SPAdes/anvi'o/CheckM/Kaiju/PhyloSift workflow.

Completed artifacts:

```text
01_metadata/_publication_reproduction/srep_kamchatka_thermal_mags_2019/metadata_audit.md
01_metadata/_publication_reproduction/srep_kamchatka_thermal_mags_2019/author_code_screening.md
01_metadata/_publication_reproduction/srep_kamchatka_thermal_mags_2019/database_decision_manifest.tsv
06_runs/_publication_reproduction/srep_kamchatka_thermal_mags_2019/mag/run_001_command.sh
07_results/_publication_reproduction/srep_kamchatka_thermal_mags_2019/mag/run_001
08_reports/publication_reproduction/srep_kamchatka_thermal_mags_2019/run_001_technical_report.md
08_reports/publication_reproduction/srep_kamchatka_thermal_mags_2019/srep_kamchatka_thermal_mags_2019_run_001_arkashin_mag_output_assertion.md
07_results/_publication_reproduction/srep_kamchatka_thermal_mags_2019/source_article
08_reports/publication_reproduction/srep_kamchatka_thermal_mags_2019/taxonomy_claim_comparison
07_results/_publication_reproduction/srep_kamchatka_thermal_mags_2019/author_code/figshare_notebooks
08_reports/publication_reproduction/srep_kamchatka_thermal_mags_2019/author_notebook_inspection
08_reports/publication_reproduction/srep_kamchatka_thermal_mags_2019/author_notebook_workflow_inspection.md
01_metadata/_publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/metadata_audit.md
01_metadata/_publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/database_decision_manifest.tsv
06_runs/_publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/mag/run_001_command.sh
07_results/_publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/mag/run_001
07_results/_publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/mag/run_001_gtdbtk_r232_standalone
08_reports/publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/run_001_technical_report.md
08_reports/publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/run_001_gtdbtk_r232_taxonomy_report.md
08_reports/publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/srep_kamchatka_thermal_mags_2019_run_002_zavarzin_mag_output_assertion.md
```

Measured run_001 output:

- Assembly: `57,667,991` bp across `40,913` contigs
- Bins: `20` MetaBAT2 bins totaling `29,325,990` bp
- CheckM2: `20` bins scored; `5` high-quality and `7` additional medium-quality bins by completeness/contamination thresholds
- Assertion: `PASS_WITH_LIMITATIONS`

Measured Zavarzin output:

- Assembly: `162,137,548` bp across `119,339` contigs
- Bins: `56` MetaBAT2 bins totaling `92,687,627` bp
- CheckM2: `56` bins scored; `22` high-quality and `19` additional medium-quality bins by completeness/contamination thresholds
- GTDB-Tk R232: `56/56` bins classified; `35` bacterial, `21` archaeal, `49` ANI-screen classifications, `4` topology-only assignments, `3` RED novelty assignments, and `3` bins with GTDB-Tk warnings
- Assertion: `PASS_WITH_LIMITATIONS`

The GTDB-Tk R232 taxonomy upgrades are completed for both Arkashin and Zavarzin as bounded add-ons using standalone GTDB-Tk 2.7.2 on the recovered `run_001` bins. The earlier nf-core/mag 5.4.2 GTDB-Tk branch failed because its GTDB-Tk 2.5.2 container is not compatible with the R232 pre-sketched Skani database layout.

The author notebooks were also downloaded and inspected without execution. The inspection found interactive anvi'o-heavy notebooks with local absolute paths, missing scripts/intermediate files, old Python 2.7.6/Python 3.6.2 kernels, repeated manual `anvi-refine` loops, CheckM v1 scripts, Kaiju imports, PhyloSift tree setup, COG/KEGG/GhostKOALA/HMM/BLAST functional sections, and no complete exact SPAdes command. Do not execute the notebooks by default. Exact execution requires a separate old-environment and manual-refinement reconstruction plan.

Do not rerun this record by default. Remaining named upgrade targets that could justify work are a selected functional claim, a selected phylogenetic claim, or explicit exact-environment reconstruction.

GTDB-Tk R232 add-on artifacts:

```text
06_runs/_publication_reproduction/srep_kamchatka_thermal_mags_2019/mag/run_001_gtdbtk_r232_standalone_command.sh
06_runs/_publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/mag/run_001_gtdbtk_r232_standalone_command.sh
07_results/_publication_reproduction/srep_kamchatka_thermal_mags_2019/mag/run_001_gtdbtk_r232_standalone
07_results/_publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/mag/run_001_gtdbtk_r232_standalone
08_reports/publication_reproduction/srep_kamchatka_thermal_mags_2019/run_001_gtdbtk_r232_taxonomy_report.md
08_reports/publication_reproduction/srep_kamchatka_thermal_mags_2019_zavarzin/run_001_gtdbtk_r232_taxonomy_report.md
```

The Arkashin add-on classified `19/20` bins with GTDB-Tk R232: `10` bacterial, `9` archaeal, and `1` unclassified. The Zavarzin add-on classified `56/56` bins: `35` bacterial and `21` archaeal. These remain modern taxonomy add-ons, not the paper's exact Kaiju/PhyloSift/CheckM taxonomy workflow.

The article Table 2/3 taxonomy-claim comparison snapshots the Nature table pages and compares them against the existing GTDB-Tk R232 summaries without rerunning MAG pipelines. It is `PASS_WITH_LIMITATIONS`: `75/76` bins were classified, both pools had bacterial and archaeal GTDB-Tk labels, `Sulfurihydrogenibium`, `Desulfurella`, Bathyarchaeia/Bathyarchaeota, and Aminicenantia/Aminicenantes-like labels were observed, Korarchaeota was observed only in Zavarzin, and exact `Aciduliprofundum` was not observed. This is a pool-level modern-taxonomy comparison only; it is not bin-by-bin manuscript MAG identity, de novo phylogeny, functional annotation, or exact Kaiju/PhyloSift/CheckM reproduction.

## Priority Order

1. Prefer a route gap over another similar 16S paper. High-value gaps are natural real-paper MAG reproduction, environmental or metagenomic functional screening, and a cleaner real shotgun taxonomic reproduction with exact metadata and database choice.
2. Do not use `bmc_biofilm_waterlines_2026` as the next concrete paper run by default; it is now complete with limitations. Its inputs remain staged under `07_results/_publication_reproduction/bmc_biofilm_waterlines_2026/input/` for reproducibility. Future work on this record should have a named upgrade target such as exact primer evidence, original taxonomy reference, source-water/disinfection comparison, or a corrected manuscript-specific statistical analysis.
3. Keep `bmc_cpe_hospital_egypt_2026` blocked until a reliable sample-to-CPE-status map is available. Do not infer resistance or CPE status from 16S outputs.
4. Treat `dada2_mock12`, `kozich_mock17`, and `gohl_mock20` as completed controlled-route evidence. They no longer justify downloads or reruns unless the selected work is a named method-fidelity upgrade.
5. Do not add a new candidate just because it is easy. Add one only when it improves route coverage, provides executable author code, supplies unusually clean metadata, or tests a database/tool decision the workspace has not yet exercised.

## Database And Tool Enrichment

Adding databases, tools, or pipelines is allowed when a selected published claim requires them and existing nf-core routes or staged databases cannot answer the claim. Before staging anything:

- Record the biological question and exact figure/table/claim.
- Record input type and expected interpreted output.
- Check whether nf-core already includes the needed tool or whether a staged database already exists.
- Record source URL, version/build, compressed size, expected extracted size, checksum or verification plan, license/reuse terms, and limitations.
- Put shared databases under `/mnt/storage/db`.
- Keep workflow/tool wrappers, configs, and command provenance in this workspace.
- Prefer pipeline-supported containerized execution over linking host executables into nf-core runs.

Do not duplicate a database if a verified storage copy or pipeline-managed asset already exists. Use a symlink, database sheet, or documented config reference when possible.

## Minimum Completion For Each New Reproduction

Each new or upgraded publication reproduction must have:

- Registry row with status, DOI, data source, route, workflow, bounded size, selected claim, expected result, current artifacts, and next action.
- Author-code screening result, even if no reusable code is found.
- Download/staging provenance under `07_results/_publication_reproduction/<publication_id>/` or a documented no-download reason.
- Exact command under `06_runs/_publication_reproduction/<publication_id>/`.
- Output assertion before interpretation.
- Report under `08_reports/publication_reproduction/<publication_id>/` that separates technical success from biological agreement.
- Database/tool decision evidence when the run depends on a non-default database or tool.

## Stop Conditions

Stop and do not run if:

- The paper or selected claim is already completed.
- Sample groups or metadata cannot be mapped to the paper claim.
- Expected disk use or database requirements are not documented.
- The route would require a new tool/database but the biological claim can be answered by an existing validated route.
- The work would only increase the count without improving route evidence.

# Mock-Community Biological Validation Plan

This document is a second-stage plan. Do not automatically download or analyze these datasets during technical nf-core validation.

The purpose is biological validation: testing whether a selected pipeline and database can recover an expected community or truth set. A dataset is useful only if it has documented composition or an accepted truth set, not merely because it is small.


## Selected First Candidate

Use `SRR33973431`, a small paired Illumina MiniSeq run from the ZymoBIOMICS D6306 Microbial Community DNA Standard, as the first biological validation candidate.

The detailed route, commands, metadata, and limitations are documented in:

```text
docs/first_mock_community_validation.md
```

This first run should validate taxonomic recovery with `nf-core/taxprofiler`. It should not be used as the first MAG or functional-screening biological validation because the dataset is small and is a DNA standard, not an environmental metagenome.

## Candidate 1: ZymoBIOMICS Microbial Community Standard

- Accession or dataset identifier: choose a documented SRA/ENA run derived from the ZymoBIOMICS Microbial Community DNA Standard, such as a published benchmarking run using D6305/D6306 material.
- Primary source: NCBI SRA or ENA record linked to a publication or the ZymoBIOMICS standard documentation.
- Expected community composition or truth set: eight bacterial and two fungal species with manufacturer-stated genomic DNA proportions for the chosen standard.
- Sequencing platform: select an Illumina shotgun run for taxprofiler and optional MAG testing; select amplicon runs only when primer/marker information is documented.
- Compressed download size: verify before use with SRA/ENA metadata; prefer less than 10 GB or use a documented subsampling command.
- License or reuse status: record the SRA/ENA public-data status and any publication reuse statement.
- Host reads: not expected for the pure microbial standard, but verify with metadata and QC.
- Suitable pipeline: `nf-core/taxprofiler` first; `nf-core/mag` only if depth and read length justify assembly.
- Required database: Kraken2/Bracken, MetaPhlAn, or another database that contains the expected bacterial and fungal species.
- Expected runtime and disk use: low to moderate for taxprofiler after database availability; higher for assembly.
- Measurable evaluation criteria: expected taxa recovered, false-positive taxa, precision and recall, relative-abundance error, unclassified-read fraction, and database-specific missed taxa.

## Candidate 2: CAMI Low-Complexity or Toy Metagenome Benchmark

- Accession or dataset identifier: CAMI challenge low-complexity or toy benchmark dataset with matching gold-standard profile.
- Primary source: CAMI benchmarking project data portal and associated publication.
- Expected community composition or truth set: CAMI-provided taxonomic and assembly/binning gold standards.
- Sequencing platform: depends on selected CAMI benchmark; choose a small Illumina shotgun dataset or a documented subsample.
- Compressed download size: verify from the CAMI portal; prefer a subset or reproducible downsampling when full data exceed 10 GB.
- License or reuse status: record the CAMI portal terms and publication citation.
- Host reads: not expected unless the selected benchmark states otherwise.
- Suitable pipeline: `nf-core/taxprofiler` for taxonomic profiling; `nf-core/mag` for assembly/binning evaluation.
- Required database: profiler database appropriate to the simulated or benchmark organisms; assembly/MAG quality tools for MAG evaluation.
- Expected runtime and disk use: moderate; assembly can exceed taxonomic profiling disk use substantially.
- Measurable evaluation criteria: expected taxa recovered, precision and recall, abundance error, assembly size and contiguity, MAG completeness and contamination, bin purity, and strain-level limitations.

## Candidate 3: ATCC or BEI Mock Microbial Community Dataset

- Accession or dataset identifier: select a public run from an ATCC or BEI-defined mock microbial community where the product composition and sequencing method are explicitly documented.
- Primary source: NCBI SRA/ENA plus ATCC/BEI product documentation or peer-reviewed benchmarking publication.
- Expected community composition or truth set: product-specific defined organism list and expected proportions when available.
- Sequencing platform: choose Illumina shotgun for taxprofiler/MAG testing or marker-gene data for ampliseq only when marker and primer metadata are complete.
- Compressed download size: verify from SRA/ENA before download; prefer less than 10 GB or use reproducible subsampling.
- License or reuse status: record public archive status and any product/publication restrictions.
- Host reads: usually absent for defined microbial communities, but verify with metadata and QC.
- Suitable pipeline: `nf-core/taxprofiler` or `nf-core/ampliseq` depending on the assay.
- Required database: marker-appropriate reference for amplicons or a species-aware shotgun taxonomic database for metagenomes.
- Expected runtime and disk use: low to moderate for amplicon/taxprofiler routes; higher if assembly is attempted.
- Measurable evaluation criteria: expected taxa recovered, false-positive taxa, precision and recall, abundance error, unclassified-read fraction, and primer/database bias.

## Selection Rules

Before choosing a dataset:

1. Confirm the truth set from the primary source.
2. Confirm compressed size and expected disk use.
3. Confirm the assay type and sequencing platform.
4. Confirm database coverage of expected organisms.
5. Write the exact download and subsampling command before running it.
6. Keep all biological validation under `07_results/_mock_validation/`, not `00_raw/`, unless the user explicitly promotes the dataset to real project input data.

## Suggested Metrics

For taxonomic profiling:

- Expected taxa recovered
- False-positive taxa
- Precision and recall
- Abundance error
- Unclassified-read fraction

For assembly and MAG validation:

- Assembly size
- N50 and contiguity
- Genome fraction recovered where a truth set exists
- MAG completeness and contamination
- Bin purity and strain ambiguity

For functional validation:

- Expected resistance or functional genes recovered when a truth set exists
- False-positive gene families
- Database and threshold sensitivity

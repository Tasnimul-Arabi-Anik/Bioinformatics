# Manuscript Reporting Checklist

Use this checklist before writing methods, publication-ready summaries, or manuscript-style claims from this workspace. A pipeline run is not manuscript-ready until the applicable evidence paths are filled in the project metadata, run records, reports, and database manifests.

## Reporting Standards Baseline

- Choose the applicable microbiome reporting checklist before interpretation: STORMS for human microbiome studies, STREAMS for environmental, synthetic, or non-human host-associated microbiome studies, and the relevant MIxS checklist/package for sequence contextual metadata.
- Record the chosen standard, version/date checked, checklist path, and any not-applicable items in `01_metadata/<project>/project_methods_checklist.tsv`.
- For marker-gene datasets, map metadata to the appropriate MIxS MIMARKS context and marker details.
- For shotgun metagenomes, map metadata to MIxS MIMS or the relevant environmental/host-associated extension.
- For MAG claims, record MIMAG-relevant fields, bin quality criteria, and whether taxonomy/quality labels are supported by GTDB-Tk, CheckM/CheckM2, BUSCO, CAT, AMBER, or documented proxy metrics.
- Do not use the existence of this checklist as evidence of compliance. Compliance requires project-specific filled rows and traceable evidence paths.

## Study Design and Metadata

- Biological question, primary endpoint, and route decision are stated before tool selection.
- Sample IDs, sample groups, inclusion/exclusion rules, and project metadata are documented.
- Host, environment, body site, sampling location/time, treatment/exposure, and relevant covariates are recorded when applicable.
- Controls are classified correctly: biological controls, mock communities, extraction blanks, PCR blanks, no-template controls, spike-ins, and negative controls are not interchangeable.
- Batch variables are recorded, including extraction batch, library batch, sequencing run/lane, operator, and storage or transport conditions when known.
- Missing metadata are explicit and not inferred from accession names alone.
- Human, clinical, indigenous, or sensitive-data restrictions are recorded before data sharing or public reporting.

## Raw Data and QC

- Raw data locations or public accessions are recorded.
- Raw read counts, read length, layout, instrument, library strategy, and assay type are reported.
- Read QC method, version, and key parameters are reported.
- Adapter and quality trimming settings are reported.
- Host removal or contaminant filtering method, database, version, and retained/removed read counts are reported, if used.
- Any removed samples or failed libraries are justified with counts and criteria.
- Negative-control and low-biomass contamination handling is described when relevant.

## Pipeline Reproducibility

- Pipeline name is recorded.
- Pipeline version or Git revision is recorded.
- Exact command line is saved under `06_runs/<project>/`.
- Container engine and image or profile are recorded.
- Local Nextflow config files are saved.
- Nextflow version and relevant environment variables are recorded.
- Logs, traces, and MultiQC or equivalent reports are retained in `10_logs/`, `07_results/`, or `08_reports/`.
- Any custom helper scripts are versioned in `09_scripts/` or kept project-specific outside reusable helpers.

## Database and Reference Provenance

- Database names, versions, releases, build dates, and source URLs are reported.
- Real database paths, storage roots, checksums where available, and download or build commands are recorded.
- License or reuse terms are reviewed before publication or redistribution.
- Database limitations are stated, including taxonomic scope, marker scope, read-length assumptions, and known reference bias.
- Deferred databases are not described as used.

## Taxonomic Profiling

- Profiler names and versions are reported.
- Database names, versions, and build dates are reported.
- Key classifier parameters, confidence thresholds, and read-length assumptions are reported.
- Bracken or abundance-estimation read length and database compatibility are recorded where relevant.
- Taxonomic rank filtering, abundance thresholds, prevalence filters, and contaminant filters are documented.
- Unclassified fraction and likely off-target/host/contaminant signal are reviewed before biological interpretation.

## Amplicon Analysis

- Marker, primer pair, amplicon region, primer-removal state, read layout, and expected insert length are reported.
- Denoising, merging, chimera removal, feature-table filtering, and taxonomy parameters are reported.
- Reference database release, classifier format, and marker compatibility are recorded.
- ASV, OTU, and legacy-reference comparisons are not mixed without an explicit compatibility rationale.
- Taxonomy-skipped QC/ASV-only runs are not used for taxonomic claims.

## Assembly, Binning, and MAGs

- Assembler, version, and assembly parameters are reported.
- Assembly filtering thresholds, minimum contig length, mapping/depth generation, and coassembly strategy are reported.
- Binning tools, versions, parameters, and refinement method are reported.
- MAG quality criteria are reported before claiming completeness, contamination, novelty, or taxonomy.
- Completeness, contamination, taxonomy, dereplication, and strain-resolution tools are named with database versions when used.
- Proxy truth-set metrics are labelled as proxy metrics and not reported as CheckM, GTDB-Tk, BUSCO, or official CAMI/AMBER unless those exact methods were run.

## Functional Annotation

- Functional pipeline and version are reported.
- ARG, BGC, AMP, virulence, plasmid, or other screening databases are named with versions and download dates.
- Input type is stated: reads, contigs, genes, bins, or MAGs.
- Thresholds and filtering parameters are reported.
- Custom HMMs, protein sets, or reference sets are archived or cited.
- Absence claims are avoided unless assembly quality, database sensitivity, and filtering thresholds support them.

## Statistics and Figures

- Downstream analysis scripts are versioned and linked to exact input tables.
- Statistical tests, model formulas, transformations, and covariates are stated.
- Multiple-testing correction is stated.
- Alpha and beta diversity choices are stated, where relevant.
- Compositional-data handling is described for relative-abundance analysis.
- Figure input tables are traceable to pipeline outputs.
- Effect sizes, uncertainty intervals, and sample counts are reported where relevant.

## Data, Code, and Protocol Availability

- Raw reads are deposited or linked through SRA, ENA, DDBJ, or an appropriate controlled-access repository.
- Assemblies, MAGs, feature tables, taxonomy tables, functional hit tables, and downstream tables are deposited or archived when they support claims.
- Existing datasets reused in the analysis are cited with identifiers or accessions.
- Custom code, notebooks, and helper scripts are made available or their access restrictions are documented.
- Protocols, primer references, extraction kits, sequencing kits, and deviations from standard protocols are recorded.
- Sensitive, human, clinical, or controlled-access restrictions are explained with access conditions.

## Minimum Evidence Before Claims

- A project blueprint audit is `PASS` or every `WARN` is resolved or explicitly limited.
- The project readiness audit is `PASS` before running generated samplesheets.
- Output assertions pass for the exact run being interpreted.
- Database decisions are selected, not merely candidates or deferred rows.
- Limitations from `08_reports/` are copied into downstream reports and methods notes.
- A future reader can trace each reported result from manuscript statement to figure/table input, pipeline output, command, metadata row, raw-data accession or path, database version, and limitation.

## External Standards To Check

- STORMS human microbiome reporting checklist: https://www.stormsmicrobiome.org/
- STREAMS environmental, synthetic, and non-human host-associated microbiome guidelines: https://streamsmicrobiome.org/
- Genomic Standards Consortium MIxS standard and checklists: https://genomicsstandardsconsortium.github.io/mixs/
- Nature Portfolio reporting standards and data, materials, code, and protocol availability policies: https://www.nature.com/nature-portfolio/editorial-policies/reporting-standards

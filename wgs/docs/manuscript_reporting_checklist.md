# WGS Manuscript Reporting Checklist

Use this checklist before writing bacterial WGS methods, results, tables, or figures from this workspace. A route output is not manuscript-ready until the project metadata, commands, database decisions, output assertions, and limitations are traceable.

## Minimum Reporting Standard

- State the biological question before choosing the route.
- Record whether the input is contigs, paired reads, a same-species cohort, or reads plus a reference.
- Record the route, workflow/tool version, container/profile, command, output directory, and assertion JSON.
- Record the real database path under `/mnt/storage/db` or the documented local candidate path.
- Do not describe a technical route PASS as biological validation.
- Do not claim outbreak relatedness, AMR phenotype, virulence, plasmid carriage, or taxonomy without project-specific evidence and limitations.

## Metadata and Study Design

- Sample IDs, isolate source, collection date/location, host/environment, and isolate metadata are recorded when available.
- Cohort membership is justified by metadata, not by accession naming alone.
- Reference-genome choice is documented for mapping, SNP, and phylogeny routes.
- Replicates, controls, sequencing platform, read layout, and library strategy are reported.
- Exclusion or failure criteria are stated before removing samples.

## Assembly and QC

- Raw read QC, trimming, assembly, and annotation routes are named with versions.
- Assembly size, contig count, N50, read depth, and contamination/completeness evidence are reported when interpreted.
- BUSCO, CheckM2, GTDB-Tk, or other quality/taxonomy calls are only reported if the exact database and version were used.
- Technical QC output does not prove isolate purity or biological correctness.

## Taxonomy, Typing, AMR, and Genes

- Species, ANI, sketch, and taxonomy calls cite the reference set or database used.
- MLST, serotype, AMR, virulence, plasmid, prophage, defense, and CRISPR calls include tool/database versions and thresholds.
- Presence/absence tables are interpreted as sequence evidence, not expression, phenotype, or clinical resistance without additional support.
- Gene absence is treated cautiously when assemblies are fragmented or coverage is low.

## SNPs, Phylogeny, and Outbreak Claims

- Same-species status and reference suitability are checked before SNP comparison.
- Core SNP alignment, SNP distance matrix, filtering rules, recombination handling, tree method, and tree support values are reported.
- Bactopia Snippy fixture validation proves local technical route execution only.
- Outbreak or transmission claims require organism-specific thresholds, epidemiological metadata, and project-specific validation.

## Figures and Tables

- Generate starter assets with:

```bash
python3 09_scripts/05_generate_wgs_manuscript_assets.py --force
```

- Keep PNG/SVG figures, source TSV/JSON files, commands, and manifests together.
- Figure captions must name the source table, route, database or reference, and limitation.
- Do not reuse validation fixture figures as project biology figures.

## Before Manuscript Claims

- `bash smoke_test.sh` passes or missing dependencies are documented.
- The project route output has a current assertion JSON.
- Database decisions are selected and traceable, not merely listed as candidates.
- Limitations from route assertions and generated reporting assets are copied into the manuscript draft.
- A future reader can trace every result from statement to figure/table input, pipeline output, command, metadata row, raw data, database/reference version, and limitation.

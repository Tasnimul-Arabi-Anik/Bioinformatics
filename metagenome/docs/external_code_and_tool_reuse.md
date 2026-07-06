# External Code and Tool Reuse

External metagenome and microbiome repositories are useful, but this workspace should not become a copied-code archive. Treat external code as evidence to inspect and selectively reuse.

## Good reasons to fetch external code

- The publication has author-provided scripts needed to reproduce a selected figure or table.
- A tool implements a biological method that nf-core does not already cover for the selected route.
- The code reveals exact parameters, filtering thresholds, taxonomy choices, or figure calculations.
- A small helper solves a repeated workspace problem, such as accession manifests, metadata audits, taxonomy aliases, contamination flags, database provenance, or figure comparison.

## Reasons not to fetch or install

- The tool is interesting but does not answer the current biological question.
- It duplicates a maintained nf-core/containerized workflow already in use.
- The repository has no clear license and would need code copied into this workspace.
- It requires large databases or environment changes without a bounded run plan.
- The output would not be biologically interpretable with the available metadata or database.

## Required audit before reuse

Record the following before executing external code:

- source URL, DOI, release, tag, or commit;
- license or reuse status;
- expected input and output;
- biological question answered;
- database and version requirements;
- estimated disk and runtime;
- whether the code is executable, documentation-only, or parameter provenance only;
- reason a small workspace helper or nf-core route is not sufficient.

## Preferred reuse pattern

1. Use nf-core or another maintained containerized workflow first.
2. Use author code to recover parameters and figure logic.
3. Import only small, licensed, reusable helper logic when it benefits multiple projects.
4. Keep paper-specific scripts, notebooks, and outputs under that paper's `_publication_reproduction` directories.
5. Do not link host executables into nf-core runs unless the pipeline explicitly supports that mode.

## Current best improvement ideas

- Metadata evidence audits for sample group and body-site mapping.
- Taxonomy synonym handling for labels such as Firmicutes/Bacillota and Proteobacteria/Pseudomonadota.
- Database provenance manifests with path, version, build date, source, size, and checksum when available.
- Standard manuscript-comparison figures for alpha diversity, top taxa, and claim-status summaries.
- Contamination and negative-control review before interpreting low-biomass or clinical microbiome studies.

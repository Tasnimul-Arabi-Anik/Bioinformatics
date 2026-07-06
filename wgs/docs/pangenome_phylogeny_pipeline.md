# Pangenome, Phylogeny, and Figure Route

Status: `READY_FOR_PANAROO_CORE_AND_SNP`

This route preserves the reusable workflow used for the *Delftia tsuruhatensis* reviewer revision:

- Panaroo pangenome analysis from same-species GFF/GFF3 files.
- Optional Roary comparator when Roary is installed.
- IQ-TREE maximum-likelihood phylogeny from the core-gene alignment.
- Strict core-SNP alignment extraction and IQ-TREE SNP tree.
- Publication-style pangenome accumulation and circular phylogeny figures.
- Tip labels, source markers, and country rings from FetchM/FetchM2 metadata.

The route lives in:

```text
04_workflows/pangenome_phylogeny/
09_scripts/run_pangenome_phylogeny.sh
```

Large databases are not required for Panaroo/Roary/IQ-TREE. Keep the workspace convention that shared databases for other routes belong under:

```text
/mnt/storage/db
```

## Quick Start

Run from the WGS workspace root:

```bash
cd ~/Work/Bioinformatics/wgs

python3 09_scripts/check_pangenome_phylogeny_route.py --json

bash 09_scripts/run_pangenome_phylogeny.sh \
  --project delftia_tsuruhatensis_26 \
  --gff-dir /path/to/gffs \
  --metadata /path/to/FetchM_or_FetchM2/metadata_output/ncbi_clean.csv \
  --threads 24 \
  --mode panaroo
```

Outputs are written by default to:

```text
07_results/<project>/pangenome_phylogeny/run_YYYYMMDD_HHMMSS/
```

Important output files:

```text
panaroo/gene_presence_absence.csv
panaroo/gene_presence_absence.Rtab
panaroo/core_gene_alignment.aln
panaroo/core_gene_alignment.strict_snps.aln
iqtree/panaroo_core.treefile
iqtree/panaroo_core.iqtree
iqtree/panaroo_core_snps.treefile
iqtree/panaroo_core_snps.iqtree
figures/Figure_pangenome_accumulation.tiff
figures/Figure_core_snp_phylogenies.tiff
figures/figure_captions.txt
tables/labels_from_fetchm.tsv
tables/core_snp_alignment_summary.tsv
run_manifest/run_parameters.txt
run_manifest/tool_versions.txt
run_manifest/run_summary.txt
```

## Existing Tooling on dulab

The WGS audit currently knows about this direct Panaroo environment:

```text
/home/ai-pc/miniconda3/envs/panaroo_env
```

The route wrapper automatically prepends this environment to `PATH` when it exists. That environment has Panaroo and IQ-TREE, which is enough for the primary Panaroo core and SNP route.

The wrapper does not require `snp-sites`; it uses:

```text
04_workflows/pangenome_phylogeny/scripts/extract_core_snps.py
```

to create a strict SNP-only alignment from the Panaroo core alignment.

## Optional Full Environment

If Roary comparison or a clean isolated environment is needed:

```bash
cd ~/Work/Bioinformatics/wgs
mamba env create -f 04_workflows/pangenome_phylogeny/envs/pangenome_phylogeny.yml
conda activate pangenome_phylogeny
```

Then run:

```bash
bash 09_scripts/run_pangenome_phylogeny.sh \
  --project <project> \
  --gff-dir <gff_dir> \
  --metadata <fetchm_metadata> \
  --mode panaroo_roary \
  --threads 24
```

Roary is run with:

```text
-i 95 -e --mafft
```

Report the Roary BLASTP identity cutoff as 95% when this comparator is used.

## Metadata Labels

The figure generator can read common FetchM/FetchM2 outputs, including:

```text
metadata_output/ncbi_clean.csv
metadata_output/ncbi_dataset_updated.tsv
project metadata TSVs with accession/country/source columns
```

It looks for:

- accession: `Assembly Accession`, `assembly_accession`, `accession`, `Sequences`, or `tree_label`
- strain label: `Organism Infraspecific Names Strain`, `strain_or_isolate`, `strain`, `isolate`, or `Assembly Name`
- country: `country`, or parsed from `Geographic Location` / `geo_loc_name`
- source: `Host`, `host`, `Isolation Source`, `isolation_source`, or `source`

The accession matcher treats `GCA_029840065.1` and `GCF_029840065.1` as the same accession key, so NCBI metadata can label trees whose tips use GCA assembly IDs.

## Figure Conventions

The route generates two main manuscript-style figures:

- pangenome accumulation curves: Panaroo panel first; Roary panel second if available.
- circular phylogeny: core-genome tree first; core-SNP tree second if available.

Tree annotations:

- source is shown as colored circular tip markers at the branch edge.
- country is shown as an outer segmented circular ring.
- strain names are drawn outside the country ring.
- node labels show UFBoot only for branches with UFBoot >= 95 and SH-aLRT >= 80.
- full SH-aLRT/UFBoot values remain in the IQ-TREE `.treefile`.

## Optional Panstripe

Panstripe is not required for the primary route. If reviewers request phylogeny-linked gene gain/loss statistics, install Panstripe in an R library or environment and run:

```bash
Rscript 04_workflows/pangenome_phylogeny/scripts/run_panstripe_optional.R \
  07_results/<project>/pangenome_phylogeny/<run>/panaroo/gene_presence_absence.Rtab \
  07_results/<project>/pangenome_phylogeny/<run>/iqtree/panaroo_core.treefile \
  07_results/<project>/pangenome_phylogeny/<run>/panstripe/core \
  1000
```

Use the core-SNP tree as a robustness comparison:

```bash
Rscript 04_workflows/pangenome_phylogeny/scripts/run_panstripe_optional.R \
  07_results/<project>/pangenome_phylogeny/<run>/panaroo/gene_presence_absence.Rtab \
  07_results/<project>/pangenome_phylogeny/<run>/iqtree/panaroo_core_snps.treefile \
  07_results/<project>/pangenome_phylogeny/<run>/panstripe/snps \
  1000
```

Interpret Panstripe interaction terms cautiously when model p-values are significant but bootstrap confidence intervals cross zero.

## Future Agent Rules

1. Read this file and `AGENTS.md` before editing the route.
2. Do not hard-code a species, strain, or accession.
3. Use same-species cohorts and consistent annotation inputs.
4. Do not put generated project outputs under `04_workflows/`.
5. Keep route outputs under `07_results/<project>/pangenome_phylogeny/`.
6. Use FetchM/FetchM2 metadata for labels whenever available.
7. Record substitution model, ModelFinder usage, UFBoot replicates, SH-aLRT replicates, Panaroo mode, and Roary identity cutoff in manuscript methods.
8. Do not duplicate databases into this route; use `/mnt/storage/db` for shared databases if a future extension needs one.
9. If adding a new reusable command, update `docs/command_index.md`.

## Reviewer-Ready Methods Template

Adapt after checking each run's `.iqtree` files:

```text
Pangenome analysis was performed using Panaroo in strict mode from consistently annotated GFF files. A Roary comparison was also performed where indicated using a 95% BLASTP identity cutoff. The Panaroo core-gene alignment was used for maximum-likelihood phylogenetic reconstruction in IQ-TREE. ModelFinder was used to select the best-fit nucleotide substitution model according to the Bayesian information criterion. Branch support was evaluated using 1,000 ultrafast bootstrap replicates and 1,000 SH-aLRT replicates. A strict core-SNP alignment was extracted from the Panaroo core-gene alignment and analyzed in IQ-TREE with ascertainment-bias correction as a robustness comparison.
```

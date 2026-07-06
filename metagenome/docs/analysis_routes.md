# Analysis Routes

Use existing nf-core routes before writing custom workflow code.

## Shotgun Taxonomy

Default route: `nf-core/taxprofiler 2.0.0`

Use for shotgun taxonomic profiling with a selected database sheet. First real-project shotgun work should usually be a bounded taxprofiler pilot.

## MAG Recovery

Default route: `nf-core/mag 5.4.2`

Use only when assembly, binning, or genome-resolved questions are biologically justified. Technical MAG output is not biological validation.

## Amplicon

Default route: `nf-core/ampliseq 2.17.0`

Use for 16S, ITS, 18S, CO1, and related amplicons after marker, primer, singleton policy, and taxonomy reference decisions are documented.

## Functional Screening

Default route: `nf-core/funcscan 3.0.0`

Use for selected AMR/BGC/AMP questions from contigs or MAGs. Database choice controls interpretation.

## Shared Database Rule

Use `/mnt/storage/db` for canonical large databases and workspace manifests/configs for route-specific references.

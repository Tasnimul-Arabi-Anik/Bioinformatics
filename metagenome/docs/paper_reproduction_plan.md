# Paper Reproduction Plan

This workspace is not ready to claim broad metagenomics readiness until it has reproduced bounded, biologically meaningful analyses from public papers. These runs must be separate from real projects and from generic nf-core technical validation.

## Selection Rules

Use a paper only when all of these are true:

- The paper is peer reviewed and has public data.
- The selected dataset is small enough to keep the workspace under the 500 GB cap.
- The selected claim has a clear expected result, truth set, or known composition.
- The analysis route maps to an existing workflow first: `nf-core/ampliseq`, `nf-core/taxprofiler`, `nf-core/mag`, or `nf-core/funcscan`.
- Any added helper script has a narrow comparison purpose and does not become a new pipeline.

Do not place public paper-reproduction data in `00_raw/`. Store downloads, staged inputs, results, and assertions under:

```text
07_results/_paper_reproduction/<reproduction_id>/
```

## Candidate Set

Initial bounded candidates are listed in:

```text
01_metadata/_paper_reproduction/paper_reproduction_manifest.tsv
```

The current candidates are:

- `dada2_mock12`: DADA2 paper mock community, 16S V4, 27 bacterial strains, `nf-core/ampliseq`.
- `kozich_mock17`: Kozich-linked HMP mock shotgun metagenome, 21 bacterial strains, `nf-core/taxprofiler`.
- `gohl_mock20`: Gohl paper even mock community, 16S V4, `nf-core/ampliseq`.

These were chosen because the public mockrobiota records include paper citations, raw read URLs, expected community descriptions, and small compressed FASTQ sizes.

## Required Workflow

Before downloading or running any paper dataset:

```bash
python3 09_scripts/07_paper_reproduction_audit.py
```

The audit must pass. It checks that:

- each paper candidate has a DOI, expected result, comparison metric, pinned pipeline, and public read URLs;
- planned public-data locations stay under `_paper_reproduction`, not `00_raw`;
- selected downloads are bounded;
- current workspace usage is below the 500 GB cap.


Prepare one selected candidate after the audit passes:

```bash
python3 09_scripts/08_prepare_paper_reproduction.py --id dada2_mock12 --download
```

This writes checksums, provenance, a route-specific samplesheet, optional metadata, and `next_command.sh` under the candidate result directory. Review `next_command.sh` before execution; it should still use Docker, a pinned pipeline release, and workspace-local outputs.

For each reproduction run, record:

- paper title, DOI, and selected claim;
- raw read URLs, retrieval time, and SHA-256 checksums;
- workflow name and pinned release;
- database name, version, location, and checksum/provenance;
- exact command, logs, trace, report, timeline, and result directory;
- PASS/FAIL/BLOCKED status based on output assertions, not directory existence.

## First Execution Order

1. `dada2_mock12`: validates amplicon ASV recovery against the DADA2 paper mock community.
2. `kozich_mock17`: validates shotgun taxonomic profiling on a known HMP mock metagenome with Kraken2/Bracken.
3. `gohl_mock20`: validates a second small amplicon paper dataset and checks whether amplicon behavior is robust across mock communities.

Do not run MAG recovery or funcscan during this first paper-reproduction layer unless a selected paper claim requires those outputs and the expected result is clearly defined.

## Readiness Claim

After 2-3 paper reproductions, the workspace may be described as technically and biologically exercised for the tested routes only. A readiness claim must name the exact routes validated, the papers reproduced, the datasets used, the metrics compared, and the remaining limitations.

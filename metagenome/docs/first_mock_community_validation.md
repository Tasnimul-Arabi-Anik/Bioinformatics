# First Mock-Community Biological Validation

This document selects the first small biological validation dataset for this workspace. It does not download data or launch analysis by itself.

## Decision

Use `SRR33973431` as the first biological mock-community validation candidate.

Primary goal:

- Test whether the workspace can recover the expected organisms from a known-composition microbial DNA standard with `nf-core/taxprofiler`.

Do not use this dataset as the first MAG, funcscan, or amplicon biological validation. It is a small shotgun DNA-standard run, so it is useful for taxonomic recovery and abundance sanity checks, not for robust assembly/binning or marker-gene validation.

## Why This Candidate

- It is small enough for the current 500 GB workspace budget.
- It is public and has direct ENA FASTQ links.
- It is paired Illumina shotgun data.
- The sample metadata identifies the material as `ZymoBIOMICS Microbial Community DNA (D6306)`.
- The sample metadata records `Zymo:Lambda Ratio` as `1:0`, so this replicate avoids the carrier-DNA mixtures in the same study.
- The expected community is manufacturer-defined: eight bacterial species at 12% genomic DNA each and two fungal species at 2% genomic DNA each.

## Primary Sources Checked

- NCBI SRA run: https://www.ncbi.nlm.nih.gov/sra/SRR33973431
- NCBI BioProject: https://www.ncbi.nlm.nih.gov/bioproject/PRJNA1275972
- ENA run metadata API: https://www.ebi.ac.uk/ena/portal/api/filereport?accession=SRR33973431&result=read_run&format=tsv
- ZymoBIOMICS D6306 product page: https://www.zymoresearch.com/products/zymobiomics-microbial-community-dna-standard

Source metadata was checked on `2026-06-25T14:19:33+06:00`.

## Dataset Metadata

| Field | Value |
| --- | --- |
| Run accession | `SRR33973431` |
| BioProject | `PRJNA1275972` |
| BioSample | `SAMN49026165` |
| Experiment | `SRX29171991` |
| Sample title | `Zymo Standard-50pg input-Rep3` |
| Reference biomaterial | `ZymoBIOMICS Microbial Community DNA (D6306)` |
| DNA input amount | `50 pg` |
| Zymo:Lambda ratio | `1:0` |
| Scientific name | `synthetic metagenome` |
| Instrument | `Illumina MiniSeq` |
| Library | `WGS`, `GENOMIC`, paired |
| Read count | `482655` spots, paired reads |
| Base count | `145761810` bases |
| ENA compressed FASTQ size | `38163011` + `38397869` bytes |

ENA FASTQ URLs:

- `https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR339/031/SRR33973431/SRR33973431_1.fastq.gz`
- `https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR339/031/SRR33973431/SRR33973431_2.fastq.gz`

ENA MD5 checksums:

- R1: `1e5ada73c8c711baa01cac596a7bcd36`
- R2: `ef118c17c6b888b91bd12e8e57205ee0`

NCBI original submitted FASTQ names and MD5 checksums are recorded separately in `01_metadata/_mock_validation/zymo_d6306_srr33973431_metadata.csv`.

## Expected Community

The expected truth table is in:

```text
templates/zymobiomics_d6306_truth.csv
```

The Zymo product page describes the D6306 DNA standard as a mixture of genomic DNA from ten microbial strains. The theoretical composition based on genomic DNA is:

- Eight bacterial species at 12% each.
- Two fungal species at 2% each.

Interpret this as a taxonomic recovery target, not as a perfect abundance expectation for every profiler. Classification abundance can shift due to genome size handling, database content, strain representation, read mapping ambiguity, and fungal database coverage.

## Recommended First Route

Run only the taxonomic profiling route first.

Biological question:

```text
Can the selected taxonomic profiler recover the ten expected Zymo D6306 organisms with limited false-positive signal from a small public shotgun run?
```

Recommended pipeline:

- `nf-core/taxprofiler`

Recommended first profiler:

- Kraken2, with Bracken if the matching Bracken database exists.

Database guidance:

- Prefer an existing species-aware Kraken2/Bracken database already present on the workstation.
- Do not copy a large database into this workspace just for this validation.
- Point the taxprofiler database sheet at the existing database path, or use a symlink under `03_databases/` only if that makes provenance clearer.
- Record database name, build date, source, real path, and size before running.
- A tiny Zymo-only database is useful as a bounded positive-control check, but it is overfit and should not be treated as a real environmental metagenome classifier.

## Bounded Download Commands

Do not place this public validation data in `00_raw/`. Keep it under `_mock_validation` unless it is promoted to a real project.

```bash
ROOT=/home/ai-pc/Work/Bioinformatics/metagenome
RUN_DIR="$ROOT/07_results/_mock_validation/zymo_d6306_srr33973431"
mkdir -p "$RUN_DIR/input" "$RUN_DIR/provenance"

du -sh "$ROOT" | tee "$RUN_DIR/provenance/workspace_size_before_download.txt"

curl -L --fail --retry 3 --retry-delay 10 \
  -o "$RUN_DIR/input/SRR33973431_1.fastq.gz" \
  "https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR339/031/SRR33973431/SRR33973431_1.fastq.gz"

curl -L --fail --retry 3 --retry-delay 10 \
  -o "$RUN_DIR/input/SRR33973431_2.fastq.gz" \
  "https://ftp.sra.ebi.ac.uk/vol1/fastq/SRR339/031/SRR33973431/SRR33973431_2.fastq.gz"

md5sum "$RUN_DIR/input/SRR33973431_1.fastq.gz" "$RUN_DIR/input/SRR33973431_2.fastq.gz" \
  | tee "$RUN_DIR/provenance/ena_fastq_md5.txt"
sha256sum "$RUN_DIR/input/SRR33973431_1.fastq.gz" "$RUN_DIR/input/SRR33973431_2.fastq.gz" \
  | tee "$RUN_DIR/provenance/ena_fastq_sha256.txt"

du -sh "$ROOT" | tee "$RUN_DIR/provenance/workspace_size_after_download.txt"
```

Expected MD5 values:

```text
1e5ada73c8c711baa01cac596a7bcd36  SRR33973431_1.fastq.gz
ef118c17c6b888b91bd12e8e57205ee0  SRR33973431_2.fastq.gz
```

## Samplesheet Setup

Copy the templates after the FASTQs are downloaded:

```bash
cp 02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_samplesheet.template.csv \
  02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_samplesheet.csv

cp 02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_databases.template.csv \
  02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_databases.csv
```

Then edit `02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_databases.csv` so `db_path` points to the real existing database.


## Current Workspace Status

Updated on `2026-06-25T14:57:30+06:00`:

- The selected ENA FASTQs have been downloaded under `07_results/_mock_validation/zymo_d6306_srr33973431/input/`.
- ENA MD5 checksums match the archive metadata.
- A bounded positive-control Kraken2 database was built at `03_databases/kraken2/zymobiomics_d6306_positive_control_v2/build`.
- `nf-core/taxprofiler` 2.0.0 completed successfully with Docker against this positive-control database.
- Biological assertion PASS: all ten expected D6306 species were recovered; unclassified reads were 0.14%.
- Resume PASS: FastQC and Kraken2 were cached; MultiQC reran.
- This remains a positive-control run only because the database contains only expected organisms. It does not test broad false-positive behavior.
- On `2026-07-04`, a separate `nf-core/taxprofiler` 2.0.0 MetaPhlAn route check
  completed against the staged MetaPhlAn Jan 2025 database under `/mnt/storage/db`.
  It is `PASS_WITH_LIMITATIONS` for route/database compatibility: 9 species-level
  rows were produced, `Cryptococcus neoformans` was not recovered, and
  `Bacillus subtilis` was represented as `Bacillus_spizizenii`.
  Report: `08_reports/mock_validation/zymo_d6306_metaphlan_mpa_vjan25_route_assertion.md`.

## Run Command

Use the existing wrapper once the FASTQs and database sheet are ready:

```bash
NXF_VER=25.04.8 bash 09_scripts/run_taxprofiler.sh \
  --samplesheet 02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_samplesheet.csv \
  --databases 02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_databases.csv \
  --outdir 07_results/_mock_validation/zymo_d6306_srr33973431/taxprofiler_zymo_pc_db/run_001 \
  --pipeline-version 2.0.0 \
  -- --run_kraken2
```

If the database sheet includes a matching Bracken database:

```bash
bash 09_scripts/run_taxprofiler.sh \
  --samplesheet 02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_samplesheet.csv \
  --databases 02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_databases.csv \
  --outdir 07_results/_mock_validation/zymo_d6306_srr33973431/taxprofiler_kraken2_bracken/run_001 \
  -- --run_kraken2 --run_bracken
```

The wrapper already uses Docker, the local Nextflow config, and `-resume`.

For the staged MetaPhlAn Jan 2025 route check:

```bash
bash 06_runs/_mock_validation/zymo_d6306_srr33973431/taxprofiler_metaphlan_mpa_vjan25_run_001_command.sh
```

## Evaluation Criteria

Record a PASS only if outputs support the biological question.

Minimum checks:

- All ten expected organisms are present at species level or an explainable near-specific rank.
- Unexpected taxa above 1% relative abundance are reviewed manually.
- Fungal recovery is interpreted against database coverage, not assumed.
- The unclassified-read fraction is recorded.
- Relative abundance error is computed for each expected organism where the profiler output supports abundance comparison.
- Commands, database provenance, and checksums are saved under the run directory.

Suggested summary columns:

```text
organism,ncbi_taxid,expected_genomic_dna_percent,observed_percent,absolute_error,recovered,notes
```

## Limitations

- This is a DNA-standard validation, not a full extraction or host-depletion validation.
- The library source is recorded as `GENOMIC`, though the sample is a defined synthetic metagenome.
- The run is intentionally small, so assembly and MAG quality conclusions would be weak.
- A taxonomic PASS does not prove that environmental samples will be biologically correct.
- Abundance agreement depends strongly on the selected database and profiler settings.

# HUMAnN Source And Size Screen - 2026-07-04

## Decision

HUMAnN is not installed and should not be downloaded by default. It is useful
only when a project asks for read-level microbial gene-family, pathway,
reaction, or stratified functional profiling from shotgun reads. It is not a
replacement for `nf-core/funcscan` contig/MAG screening, and it is not currently
part of the cached operational `nf-core/taxprofiler` 2.0.0 route in this
workspace.

## Local Check

No HUMAnN, ChocoPhlAn, or UniRef database tree was found under
`/mnt/storage/db` on 2026-07-04. The only related storage asset found was the
verified MetaPhlAn marker database at
`/mnt/storage/db/metaphlan/mpa_vJan25_CHOCOPhlAnSGB_202503`.

The cached `04_workflows/nextflow_home/assets/nf-core/taxprofiler` tree was
searched for `humann`, `HUMAnN`, `run_humann`, `uniref`, and `chocophlan`; no
HUMAnN module or run parameter was found.

## Source Evidence

- HUMAnN user manual: https://github.com/biobakery/humann
- Current downloader code: https://raw.githubusercontent.com/biobakery/humann/master/humann/tools/humann_databases.py
- HUMAnN software license: https://raw.githubusercontent.com/biobakery/humann/master/LICENSE

The manual describes HUMAnN as functional profiling from metagenomic or
metatranscriptomic reads and lists outputs including MetaPhlAn profile,
gene-family, reaction, and pathway-abundance tables.

The manual's database-size examples list ChocoPhlAn full at about 16.4 GB,
UniRef90 DIAMOND at about 20.7 GB, UniRef90 EC-filtered at about 0.9 GB,
UniRef50 DIAMOND at about 6.9 GB, and UniRef50 EC-filtered at about 0.3 GB.
Those figures do not include temporary files, output directories, or any
workflow cache overhead.

The current master downloader map differs from the older size examples and
currently points to v4-alpha resources:

- `https://huttenhower.sph.harvard.edu/humann_data/chocophlan/chocophlan.v4_alpha.tar.gz`
- `https://huttenhower.sph.harvard.edu/humann_data/chocophlan/chocophlan_EC_FILTERED.v4_alpha.tar.gz`
- `https://huttenhower.sph.harvard.edu/humann_data/uniprot/uniref_ec_filtered/uniref90_annotated_v4_alpha_ec_filtered.tar.gz`
- `https://huttenhower.sph.harvard.edu/humann_data/full_mapping_v4_alpha.tar.gz`

Because of this mismatch, do not start a HUMAnN download until the runtime and
database generation are selected together.

## Reuse And Citation Gate

HUMAnN software is MIT licensed. Database reuse is still gated because the
selected bundle may include ChocoPhlAn, UniRef/UniProt, MetaCyc-derived mapping,
and other components with separate citation and redistribution expectations.
Before staging a database, record selected component terms, source URLs,
compressed sizes, extracted sizes, and checksums or observed `sha256sum` values.

## Practical Next Command

If a project genuinely needs HUMAnN, first select and document the runtime:

```bash
python3 09_scripts/28_audit_shared_databases.py --json
grep -n '^humann_chocophlan_uniref' 01_metadata/_shared_databases/comprehensive_database_install_queue.tsv
grep -n '^humann_chocophlan_uniref' 01_metadata/_shared_databases/shared_database_relocation_manifest.tsv
```

Then create a versioned staging directory under `/mnt/storage/db/humann/`, not
`00_raw`, and record the exact command and provenance before download.

# Existing Database Reuse Scan - 2026-07-03

## Result

The useful direction is reuse-first, not install-everything-first.

This scan looked for previously installed metagenomics databases and tool/database
bundles before starting more large downloads. It confirmed two reusable local
database candidates and linked them into `/mnt/storage/db` by reference:

- `/mnt/storage/db/checkm/2015_01_16/current` -> `/home/ai-pc/checkm_database`
- `/mnt/storage/db/abricate/legacy_abricate_env/current` -> `/home/ai-pc/miniconda3/envs/abricate_env/db`

These are symlinks, not duplicate payload copies. Provenance files were written
next to each storage reference:

- `/mnt/storage/db/checkm/2015_01_16/provenance.tsv`
- `/mnt/storage/db/checkm/2015_01_16/checksums.md5`
- `/mnt/storage/db/abricate/legacy_abricate_env/provenance.tsv`
- `/mnt/storage/db/abricate/legacy_abricate_env/sequences.md5`

The structured scan table is:

```text
08_reports/workspace_consolidation/existing_database_reuse_scan_20260703.tsv
```

## Confirmed Reuse Candidates

CheckM1 legacy database:

- Existing path: `/home/ai-pc/checkm_database`
- Observed size: `1.7G`
- Important markers: `checkm_data_2015_01_16.tar.gz`, `hmms/checkm.hmm`, `genome_tree/`, `taxon_marker_sets.tsv`, `distributions/`, `pfam/`, and `img/`
- Archive md5: `631012fa598c43fdeb88c619ad282c4d`
- `hmms/checkm.hmm` md5: `a0db88d77c8588478447f161f1d968e8`
- Limitation: this is CheckM1 legacy data, not CheckM2. Use it only when a project blueprint selects CheckM1 compatibility or a historical method needs CheckM1.

ABRicate auxiliary databases:

- Existing path: `/home/ai-pc/miniconda3/envs/abricate_env/db`
- Observed size: `65M`
- Indexed databases observed: `argannot`, `bacmet2`, `card`, `ecoh`, `ecoli_vf`, `megares`, `ncbi`, `plasmidfinder`, `resfinder`, `upec_expec_vf`, `vfdb`, and `victors`
- Limitation: local upstream release dates and reuse terms are not fully recorded. Treat this as a reusable candidate for explicit ABRicate-style screening, not as publication-ready evidence until selected upstream database terms and versions are reviewed.

## Not Complete Databases

GTDB-Tk:

- No complete GTDB-Tk reference data package was found locally.
- `/mnt/storage/db/gtdbtk/r232/staging/gtdbtk_data.tar.gz` is only a `24031232` byte partial archive from a debug/timeout run.
- GTDB-Tk host package caches exist under miniconda, but those are executables, not the `GTDBTK_DATA_PATH` reference package.
- iPHoP has GTDB-derived internal files, but those are not a reusable GTDB-Tk reference package.

CheckM2:

- A CheckM2 host package cache exists under miniconda, but no CheckM2 reference DIAMOND/model database was found.
- Keep CheckM2 in source-confirmation/download planning.

BUSCO:

- Only work-cache or tool-helper fragments were found.
- Do not promote these as lineage datasets. BUSCO lineage choice still needs project context.

antiSMASH:

- `/home/ai-pc/miniconda3/envs/antismash_env` exists and is large, but this scan did not confirm a production antiSMASH database state.
- Prefer nf-core/containerized antiSMASH unless a project explicitly selects standalone antiSMASH and passes the database check.

CARD/RGI:

- CARD-like resources were seen in ABRicate, Pharokka/PhageFlow, and work-cache contexts.
- Do not treat those as a ready CARD/RGI database. The ABRicate CARD subdatabase is linked only as an ABRicate candidate; RGI/CARD still needs official source confirmation if selected.

PhageFlow databases:

- CheckV, geNomad, iPHoP, PhaBOX, Pharokka, and Phold trees already exist under `/mnt/storage/db`.
- They remain external/non-selected for this metagenome workspace unless a viral/phage route explicitly promotes them with source, reuse, checksum, and interpretation documentation.

## Practical Next Step

Do not re-download CheckM1 or ABRicate auxiliary DBs. Use the storage symlinks when a project explicitly selects those tools.

For comprehensive MAG readiness, the next large missing database is still GTDB-Tk R232. If no complete local GTDB-Tk package appears in a later scan, resume the official R232 archive download and verify the published md5 before marking it ready.

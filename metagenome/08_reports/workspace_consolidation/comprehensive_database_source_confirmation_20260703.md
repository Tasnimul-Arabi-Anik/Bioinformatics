# Comprehensive Database Source Confirmation - 2026-07-03

## BUSCO ODB12 Prokaryote Lineages

Status: `STAGED_TO_STORAGE_VERIFIED`

- Target: `/mnt/storage/db/busco/odb12_2026_05_22/current`
- Bacteria lineage: `/mnt/storage/db/busco/odb12_2026_05_22/bacteria_odb12_current`
- Archaea lineage: `/mnt/storage/db/busco/odb12_2026_05_22/archaea_odb12_current`
- Official manifest: `https://busco-data.ezlab.org/v5/data/file_versions.tsv`
- Manifest md5: `dadbe48e909083f816eab8efb874bc34`
- Selected archives: `bacteria_odb12.2026-05-22.tar.gz` and `archaea_odb12.2026-05-22.tar.gz`
- Expected md5s from manifest: `a00b520c960409e7ffa01252e09cb733` and `1575580e6537de044eddf2ceffb0560b`
- Observed total size after staging: `168M`
- Limitation: broad prokaryotic lineages are useful first-pass QC support, but a narrower lineage is preferable once taxonomy is known.

## CheckM2 v1.1.0 Database

Status: `STAGED_TO_STORAGE_VERIFIED`

- Target: `/mnt/storage/db/checkm2/v1.1.0/current`
- DMND symlink: `/mnt/storage/db/checkm2/v1.1.0/current_dmnd`
- Source record: `https://zenodo.org/records/14897628`
- Direct archive: `https://zenodo.org/records/14897628/files/checkm2_database.tar.gz?download=1`
- Size from HEAD/source: `1,735,095,710` bytes, reported as 1.7 GB by Zenodo
- Expected md5: `07c10655620843b517d0df0c160d911f`
- Observed md5: `07c10655620843b517d0df0c160d911f`
- Observed total size after staging: `4.5G`
- Completion marker: `/mnt/storage/db/checkm2/v1.1.0/staging/provenance_complete.txt`
- Completed UTC: `2026-07-03T17:04:48Z`
- Source metadata: Zenodo Version 3, published 2025-02-20, CC-BY-4.0, compatible with DIAMOND 2.1.11
- Staging command: `06_runs/_shared_databases/comprehensive_build/checkm2_v1_1_0_download_extract.sh`
- Staging log: `10_logs/comprehensive_database_build/checkm2_v1_1_0_download_extract_20260703T163924Z.log`
- Limitation: CheckM2 estimates MAG completeness/contamination; it does not provide taxonomy and does not replace GTDB-Tk.

## GTDB-Tk R232 Reference Data

Status: `STAGED_TO_STORAGE_VERIFIED`

- Target: `/mnt/storage/db/gtdbtk/r232/current`
- Current symlink target: `/mnt/storage/db/gtdbtk/r232/extracted/release232`
- Source archive: `https://data.ace.uq.edu.au/public/gtdb/data/releases/latest/auxillary_files/gtdbtk_package/full_package/gtdbtk_data.tar.gz`
- Archive bytes: `60,806,405,195`
- Expected md5: `25a59e0352b1fd150c589f56559767d4`
- Observed md5: `25a59e0352b1fd150c589f56559767d4`
- Observed total size after staging: `151G`
- Completion marker: `/mnt/storage/db/gtdbtk/r232/staging/provenance_complete.txt`
- Completed UTC: `2026-07-03T23:20:21Z`
- Staging command: `06_runs/_shared_databases/comprehensive_build/gtdbtk_r232_download_extract.sh`
- Staging log: `10_logs/comprehensive_database_build/gtdbtk_r232_download_extract_20260703T135021Z.log`
- Limitation: GTDB-Tk provides genome taxonomy/placement; it does not replace MAG quality metrics such as CheckM2, CheckM1, or BUSCO.

## CARD/RGI

Status: `SOURCE_CONFIRMED_TERMS_GATED_NOT_DOWNLOADED`

- CARD download page: `https://card.mcmaster.ca/download`
- Automated data endpoint: `https://card.mcmaster.ca/latest/data`
- Automated ontology endpoint: `https://card.mcmaster.ca/latest/ontology`
- RGI repository: `https://github.com/arpcard/rgi`
- Latest CARD data observed on source page: May 2025 release, version `4.0.1`, dated `2025-05-29`
- `latest/data` HEAD: `card-data.tar.bz2`, `4,620,455` bytes, Last-Modified `2025-05-30 15:05:22 GMT`
- `latest/ontology` HEAD: `card-ontology.tar.bz2`, `1,095,660` bytes, Last-Modified `2025-05-30 15:06:25 GMT`
- RGI GitHub latest release observed: `6.0.8`, dated `2026-05-20`
- Biological use: CARD/RGI AMR model and ontology interpretation when a project needs CARD-specific AMR calls rather than AMRFinderPlus or ABRicate-style homology screening.
- Terms gate: CARD and RGI pages state commercial-organization use or reproduction requires McMaster permission; CARD ontologies are separately listed as CC-BY-4.0. Do not stage CARD data automatically until project use and terms are approved.
- Limitation: CARD/RGI calls are model/database-version dependent and should not be merged with AMRFinderPlus/ABRicate counts without method harmonization.

## MetaPhlAn `mpa_vJan25_CHOCOPhlAnSGB_202503` Marker Database

Status: `STAGED_TO_STORAGE_VERIFIED`

- Target: `/mnt/storage/db/metaphlan/mpa_vJan25_CHOCOPhlAnSGB_202503/current`
- Current symlink target: `/mnt/storage/db/metaphlan/mpa_vJan25_CHOCOPhlAnSGB_202503/extracted`
- Workspace database sheet: `03_databases/taxprofiler/metaphlan_mpa_vJan25_CHOCOPhlAnSGB_202503_storage_databases.csv`
- Upstream database listing: `http://cmprod1.cibio.unitn.it/biobakery4/metaphlan_databases/`
- Upstream Bowtie2 index listing: `http://cmprod1.cibio.unitn.it/biobakery4/metaphlan_databases/bowtie2_indexes/`
- Latest-index marker: `mpa_latest` observed as `mpa_vJan25_CHOCOPhlAnSGB_202503` on `2026-07-04`
- Source archive: `http://cmprod1.cibio.unitn.it/biobakery4/metaphlan_databases/mpa_vJan25_CHOCOPhlAnSGB_202503.tar`
- Listed source archive size: `4.8G`
- Observed source md5: `f5d0b70b22eb6450c344ba44429b5c9c`
- Official Bowtie2 index archive: `http://cmprod1.cibio.unitn.it/biobakery4/metaphlan_databases/bowtie2_indexes/mpa_vJan25_CHOCOPhlAnSGB_202503_bt2.tar`
- Listed Bowtie2 index archive size: `33G`
- Observed Bowtie2 index md5: `75810d09663cb0fe10eb063584ed1eaa`
- Final staged size: `75G`; extracted current directory: `38G`
- Verified route-facing files: `.pkl`, SGB/VSG marker FASTA archives, `6` `.bt2l` index files, `mpa_latest`, `.nwk`, marker-info, and species files.
- Staging command: `06_runs/_shared_databases/comprehensive_build/metaphlan_mpa_vjan25_download_extract.sh`
- Build log: `10_logs/comprehensive_database_build/metaphlan_mpa_vjan25_download_extract_20260704T065829Z.log`
- Completion marker: `/mnt/storage/db/metaphlan/mpa_vJan25_CHOCOPhlAnSGB_202503/staging/provenance_complete.txt`
- Biological use: marker-based species/SGB profiling from shotgun metagenomic reads when selected by project blueprint or reproduction target.
- Limitation: MetaPhlAn marker-based profiling can miss organisms lacking represented markers, has database-version-specific relative abundance behavior, and is not genome recovery or a truth set. Staged database availability is not a biological validation or default project selection.

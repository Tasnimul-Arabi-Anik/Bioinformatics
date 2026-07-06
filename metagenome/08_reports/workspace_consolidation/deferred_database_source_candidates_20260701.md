# Deferred Database Source Candidate Audit

Generated: 2026-07-01

This note records the official source pages used to improve deferred shared-database planning rows in `01_metadata/_shared_databases/shared_database_relocation_manifest.tsv`. No databases were downloaded, installed, moved, or deleted. These are source candidates and reuse cautions only; every staged database still needs a project blueprint or validation plan with exact version/build, compressed and extracted size, checksum, path under `/mnt/storage/db`, license/reuse review, interpreted output, and known limitation.

## Updated Rows

- MAG taxonomy/QC: GTDB-Tk, CheckM2/CheckM, BUSCO lineages, and CAT/BAT now point to official documentation or release locations.
- Shotgun profiling: larger Kraken2/Bracken, MetaPhlAn, HUMAnN, Kaiju, and Centrifuge rows now identify official source candidates and disk-size planning notes where the source documentation provided them.
- Amplicon references: SILVA, UNITE, PR2, and MIDORI rows now point to official release/download pages and keep marker/project selection gated.
- Functional screening: CARD/RGI, DeepARG, antiSMASH, AMP/DRAMP, and ABRicate rows now carry source candidates plus reuse cautions.

## Source Pages Consulted

- GTDB-Tk install/reference-data docs: https://ecogenomics.github.io/GTDBTk/installing/index.html
- CheckM2 GitHub/database docs: https://github.com/chklovski/CheckM2
- BUSCO user guide: https://busco.ezlab.org/busco_userguide.html
- CAT_pack database docs: https://github.com/MGXlab/CAT_pack
- Ben Langmead Kraken2/Bracken index zone: https://benlangmead.github.io/aws-indexes/k2
- MetaPhlAn 4 docs: https://github.com/biobakery/MetaPhlAn/wiki/MetaPhlAn-4
- HUMAnN database docs: https://github.com/biobakery/humann
- Kaiju database docs: https://github.com/bioinformatics-centre/kaiju
- Centrifuge manual/indexes: https://ccb.jhu.edu/software/centrifuge/manual.shtml
- SILVA release/archive docs: https://www.arb-silva.de/documentation/release-1381/
- UNITE repository: https://unite.ut.ee/repository.php
- PR2 database: https://pr2-database.org/
- MIDORI2 reference database: https://www.reference-midori.info/
- CARD download/terms page: https://card.mcmaster.ca/download
- DeepARG GitHub/runtime docs: https://github.com/gaarangoa/deeparg
- antiSMASH install/database docs: https://docs.antismash.secondarymetabolites.org/install/
- DRAMP database: https://dramp.cpu-bioinfor.org/
- ABRicate database docs: https://github.com/tseemann/abricate

## Interpretation

The update reduces ambiguity for future agents but does not change the install posture. A row with `OFFICIAL_SOURCE_CANDIDATE_RECORDED` still means `DEFERRED_UNTIL_PROJECT_NEED`: do not stage the database until the biological question, input type, output interpretation, exact source release, expected disk use, reuse terms, and limitation are documented.

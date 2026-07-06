# External Phage Storage Asset Status - 2026-07-04

## Decision

The phage-related roots under `/mnt/storage/db` are known external assets, not metagenome-workspace databases. Do not delete, move, promote, or use them for workspace analysis unless a project blueprint or validation plan explicitly selects a viral/phage route and records source, version, checksum, reuse terms, biological reason, interpreted output, and limitations.

This report exists to prevent duplicate downloads and accidental promotion while another PhageFlow-oriented session may own these resources.

Generated UTC: `2026-07-06T12:19:12+00:00`

## Current Assets

| Asset | Path | Current storage evidence | Queue status | Generated status | Current action | Main limitation |
| --- | --- | --- | --- | --- | --- | --- |
| `checkv` | `/mnt/storage/db/checkv` | 6.366 GB; latest modified `2026-07-01T08:06:58+00:00`; recently modified `False`; active processes `0` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | Leave external and unpromoted; revisit only if a viral genome quality route is selected in a project blueprint or validation plan. | Documented as external/non-selected only; source URL, full checksum manifest, and reuse terms are insufficient for workspace analysis claims. |
| `genomad` | `/mnt/storage/db/genomad` | 1.371 GB; latest modified `2026-07-01T08:28:43+00:00`; recently modified `False`; active processes `0` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | Leave external and unpromoted; revisit only if a virus/plasmid classification route is selected in a project blueprint or validation plan. | Documented as external/non-selected only; exact remote source URL, full checksum manifest, and reuse terms are insufficient for workspace analysis claims. |
| `iphop` | `/mnt/storage/db/iphop` | 293.7 GB; latest modified `2026-07-03T13:46:43+00:00`; recently modified `False`; active processes `0` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | Leave external and unpromoted; revisit only if a viral/phage host-prediction route is selected in a project blueprint or validation plan, then review source/reuse, run integrity checks, and add a concrete shared-manifest record if justified. | Documented as external/non-selected only; not safe for workspace analysis claims because source page, reuse terms, biological route need, full integrity verification, and validation are not complete here. |
| `phabox` | `/mnt/storage/db/phabox` | 2.496 GB; latest modified `2026-07-01T10:10:52+00:00`; recently modified `False`; active processes `0` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | Leave external and unpromoted; revisit only if a PhaBOX-style phage analysis route is selected in a project blueprint or validation plan. | Documented as external/non-selected only; source/version evidence is weak and not sufficient for workspace analysis claims. |
| `pharokka` | `/mnt/storage/db/pharokka` | 1.748 GB; latest modified `2026-07-01T08:19:31+00:00`; recently modified `False`; active processes `0` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | Leave external and unpromoted; revisit only if a phage genome annotation route is selected in a project blueprint or validation plan. | Documented as external/non-selected only; component database terms and full checksums are insufficient for workspace analysis claims. |
| `phold` | `/mnt/storage/db/phold` | 12.978 GB; latest modified `2026-07-01T08:57:33+00:00`; recently modified `False`; active processes `0` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | `DOCUMENTED_EXTERNAL_DO_NOT_USE` | Leave external and unpromoted; revisit only if a phage protein annotation route is selected in a project blueprint or validation plan. | Documented as external/non-selected only; model/database licensing and full checksums are insufficient for workspace analysis claims. |

## iPHoP Current-State Check

- Audit timestamp: `2026-07-06T11:29:49+00:00`
- Status: `EXTERNAL_CURRENT_PRESENT_REVIEW_REQUIRED`; use state: `EXTERNAL_CURRENT_PRESENT_NOT_SELECTED`
- Root size: `293.7` GB
- Active process count: `0`
- `/current` symlink present: `True`
- `/current` target: `/mnt/storage/db/iphop/iphop_iPHoP.latest_rw_1783081126`
- Extracted md5 manifest: `/mnt/storage/db/iphop/iphop_iPHoP.latest_rw_1783081126/md5checkfile.txt` with `406` entries
- Safe to use for workspace analysis: `False`
- Safe to cleanup: `False`

## Promotion Gate

Promote one of these assets into the shared manifest only after all of the following are true:

1. A project blueprint or validation plan selects a viral/phage biological question.
2. The route, input type, interpreted output, and expected limitations are recorded.
3. Exact upstream source URL or DOI, version/build, compressed and extracted sizes, and checksum or file-manifest evidence are recorded.
4. License/reuse and citation requirements are reviewed for the selected asset and component databases/models.
5. A small validation or route-compatibility check proves the selected runtime can consume the database.

Until then, keep these assets in `01_metadata/_shared_databases/unregistered_storage_asset_review.tsv` as documented external do-not-use records. Their presence should reduce duplicate downloads, not expand the metagenome workspace scope.

## Verification Commands

```bash
python3 09_scripts/28_audit_shared_databases.py --json
python3 09_scripts/36_audit_iphop_staging.py --json
python3 09_scripts/37_write_external_phage_storage_status.py --json
```

Generated from the unregistered storage review queue, the shared-database unregistered-assets audit, and the read-only iPHoP staging audit.

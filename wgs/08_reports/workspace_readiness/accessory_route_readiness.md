# WGS Accessory Route Readiness

Status: `PASS_WITH_LIMITATIONS`
Checked UTC: `2026-07-06T16:00:14+00:00`

This is a route-readiness audit, not biological validation. It is intended to prevent future agents from reinstalling tools or downloading databases before checking what already exists.

## Status Counts

- `READY_BACTOPIA_TOOL_NEEDS_VALIDATION`: `3`
- `TECHNICAL_BACTOPIA_DEFENSEFINDER_PASS_WITH_LIMITATIONS`: `1`
- `TECHNICAL_DIRECT_ABRICATE_PASS_WITH_LIMITATIONS`: `2`
- `TECHNICAL_DIRECT_ABRICATE_PLASMID_SCREEN_PASS_LIMITED`: `1`
- `TECHNICAL_DIRECT_MINCED_PASS_WITH_LIMITATIONS`: `1`

## Validation Evidence

- ABRicate status: `TECHNICAL_PASS_WITH_LIMITATIONS`
- ABRicate report: `08_reports/workspace_readiness/accessory_abricate_legacy_validation.md`
- DefenseFinder status: `TECHNICAL_PASS_WITH_LIMITATIONS`
- DefenseFinder report: `08_reports/workspace_readiness/accessory_defensefinder_validation.md`
- CRISPR MinCED status: `TECHNICAL_PASS_WITH_LIMITATIONS`
- CRISPR MinCED report: `08_reports/workspace_readiness/accessory_crispr_minced_validation.md`

## Route Recommendations

| Question | Route area | Readiness | Recommendation |
| --- | --- | --- | --- |
| `WGS_Q009` | `amr_blast_screen` | `TECHNICAL_DIRECT_ABRICATE_PASS_WITH_LIMITATIONS` | Use Bactopia AMRFinderPlus first for AMR; use ABRicate for ResFinder/NCBI/CARD-style BLAST screening when the database and thresholds are selected. |
| `WGS_Q010` | `virulence_gene_screen` | `TECHNICAL_DIRECT_ABRICATE_PASS_WITH_LIMITATIONS` | Use ABRicate VFDB/Victors only when virulence-gene presence is the selected question and thresholds are documented. |
| `WGS_Q011` | `plasmid_screen` | `TECHNICAL_DIRECT_ABRICATE_PLASMID_SCREEN_PASS_LIMITED` | Use Bactopia plasmidfinder or mobsuite for project plasmid questions; ABRicate plasmidfinder is a bounded technical fallback. |
| `WGS_Q012` | `mobile_elements` | `READY_BACTOPIA_TOOL_NEEDS_VALIDATION` | Use only after the project specifies insertion-sequence or mobile-element boundaries as an interpretable output. |
| `WGS_Q013` | `prophage` | `READY_BACTOPIA_TOOL_NEEDS_VALIDATION` | Use Bactopia phispy first for isolate-WGS prophage screening; geNomAD can be selected when phage/plasmid classification is explicitly needed. |
| `WGS_Q014` | `defense_systems` | `TECHNICAL_BACTOPIA_DEFENSEFINDER_PASS_WITH_LIMITATIONS` | Use Bactopia DefenseFinder when antiviral defense systems are the selected biological question and model provenance is reported. |
| `WGS_Q015` | `crispr` | `TECHNICAL_DIRECT_MINCED_PASS_WITH_LIMITATIONS` | Use direct MinCED for CRISPR array and spacer extraction when WGS_Q015 is selected; defer spacer target matching until a database is selected. |
| `WGS_Q021` | `pangenome` | `READY_BACTOPIA_TOOL_NEEDS_VALIDATION` | Use with same-species cohorts and consistent annotation only. |

## Database Decisions

| Database | Exists | Decision |
| --- | --- | --- |
| `abricate_legacy` | `True` | REUSABLE_WITH_LIMITATIONS_AS_STORAGE_SYMLINK_TO_EXISTING_ENV_DB |
| `genomad` | `True` | SHARED_DB_AVAILABLE_NEEDS_WGS_ROUTE_VALIDATION |
| `gtdbtk_r232` | `True` | REGISTERED_SHARED_DB_AVAILABLE_WHEN_ROUTE_SELECTED |
| `checkm2_v1_1_0` | `True` | REGISTERED_SHARED_DB_AVAILABLE_WHEN_ROUTE_SELECTED |
| `busco_odb12` | `True` | REGISTERED_SHARED_DB_AVAILABLE_WHEN_ROUTE_SELECTED |
| `amrfinderplus` | `True` | REGISTERED_SHARED_DB_AVAILABLE_WHEN_ROUTE_SELECTED |
| `defensefinder_models` | `True` | READY_AFTER_BACTOPIA_VALIDATION_WITH_MODEL_TAR_IN_SHARED_DB |

## Practical Next Step

Use validated ABRicate, DefenseFinder, and MinCED only when a project selects those questions. For richer plasmid, prophage, mobile-element, CRISPR spacer-target, or pangenome analyses, validate the corresponding route and database before real project use.

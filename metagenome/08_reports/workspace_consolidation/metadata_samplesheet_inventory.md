# Metadata and Samplesheet Inventory

Status: `PASS`

Generated: `2026-07-06T11:29:49+00:00`

## Summary

- Projects/contexts inventoried: `11`
- Real projects: `1`
- Metadata files: `181`
- Samplesheets: `39`
- Raw roots: `4`
- Samplesheet path references: `553`
- Missing non-template path references: `0`
- Missing template/gated path references: `4`
- Cleanup review candidates: `3`
- Errors: `0`
- Warnings: `0`

## Project Readiness

| Project | Class | Raw FASTQ | Master rows | Blueprint | Readiness | Eligible routes | Next action |
| --- | --- | ---: | ---: | --- | --- | --- | --- |
| `_blueprint_demo` | `validation_or_internal` | 0 | 0 | `WARN` | `FAIL` |  | keep as validation/internal provenance unless a specific cleanup review approves removal |
| `_intake_smoke` | `validation_or_internal` | 0 | 4 | `` | `FAIL` |  | keep as validation/internal provenance unless a specific cleanup review approves removal |
| `_mag_biological_validation` | `validation_or_internal` | 0 |  | `` | `` |  | keep as validation/internal provenance unless a specific cleanup review approves removal |
| `_mock_validation` | `validation_or_internal` | 0 |  | `` | `` |  | keep as validation/internal provenance unless a specific cleanup review approves removal |
| `_paper_reproduction` | `validation_or_internal` | 0 |  | `` | `` |  | keep as validation/internal provenance unless a specific cleanup review approves removal |
| `_publication_reproduction` | `validation_or_internal` | 0 |  | `` | `` |  | keep as validation/internal provenance unless a specific cleanup review approves removal |
| `_real_manuscript_screening` | `validation_or_internal` | 0 |  | `` | `` |  | keep as validation/internal provenance unless a specific cleanup review approves removal |
| `_shared_databases` | `validation_or_internal` | 0 |  | `` | `` |  | keep as validation/internal provenance unless a specific cleanup review approves removal |
| `_workspace_capabilities` | `validation_or_internal` | 0 |  | `` | `` |  | keep as validation/internal provenance unless a specific cleanup review approves removal |
| `bmc_abx_cbm_colitis_2024` | `real_project` | 60 | 30 | `PASS` | `PASS` | ampliseq:30 | ready for route-specific biological/database decision |
| `project_a` | `demo_or_example` | 0 | 4 | `` | `FAIL` |  | review before cleanup; do not treat as real project input |

## Samplesheet Path References

Template and `needs-local-db` samplesheets are allowed to contain placeholder or local-only paths. They are counted separately from concrete non-template samplesheet path failures.

- `02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_databases.needs-local-db.csv`: rows `2`, path refs `2`, missing `2`, relative `0`, template `True`; template/gated references; not counted as concrete missing paths
- `02_samplesheets/_mock_validation/zymo_d6306_taxprofiler_databases.template.csv`: rows `2`, path refs `2`, missing `2`, relative `0`, template `True`; template/gated references; not counted as concrete missing paths
- `02_samplesheets/bmc_abx_cbm_colitis_2024/ampliseq_samplesheet.tsv`: rows `30`, path refs `60`, missing `0`, relative `0`, template `False`; concrete references

## Cleanup Position

Cleanup candidates are review-only. Do not delete demo/example metadata, samplesheets, or raw roots without explicit user approval and provenance review.

## Issues

No WARN or ERROR issues found.

## Report Files

- JSON: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/metadata_samplesheet_inventory.json`
- Projects TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/metadata_samplesheet_inventory_projects.tsv`
- Metadata files TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/metadata_samplesheet_inventory_metadata_files.tsv`
- Samplesheets TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/metadata_samplesheet_inventory_samplesheets.tsv`
- Raw roots TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/metadata_samplesheet_inventory_raw_roots.tsv`
- Cleanup candidates TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/metadata_samplesheet_inventory_cleanup_candidates.tsv`

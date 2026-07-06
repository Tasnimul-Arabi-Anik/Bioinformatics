# Comprehensive Workspace Readiness

Status: `PASS_WITH_LIMITATIONS`

Generated: `2026-07-06T12:19:13+00:00`

## Bottom Line

The workspace is ready for bounded, documented metagenomics pilots through nf-core wrappers, with important limitations. It is not a complete offline installation for every metagenomic question, and cleanup remains approval-gated.

## Summary

- Workspace usage: `367.671` GB of `500.0` GB
- Workspace filesystem free: `427.683` GB of `1831.666` GB (`76%` used)
- Shared database storage usage: `602.871` GB at `/mnt/storage/db`
- Shared database filesystem free: `2877.26` GB of `3666.448` GB (`18%` used)
- Source audits: `11`
- Installation posture: `BOUNDED_NFCORE_READY_WITH_DEFERRED_INSTALL_GATES`
- Large database install gate: `project_blueprint_or_validation_plan_required`
- Default database policy: `use_verified_storage_assets_when_biologically_justified_and_defer_other_databases`
- Manuscript/reporting checklist: `AVAILABLE_REVIEW_GATE` at `docs/manuscript_reporting_checklist.md`
- Manuscript/reporting gate: `required_before_manuscript_style_or_publication_ready_claims`
- Oldest source audit timestamp: `2026-07-06T11:29:49+00:00`
- Newest source audit timestamp: `2026-07-06T12:19:12+00:00`
- Maximum source audit age at roll-up: `49.4` minutes
- Source audit stale warning threshold: `1440.0` minutes
- Future-agent readiness: `PASS` with `49` matrix rows, `28` ready/gated rows, `0` errors, and `0` warnings
- Routes usable with limitations: `4` of `4`
- Verified storage databases: `9`
- Unregistered storage assets: `6` / `318.659` GB
- Recently modified unregistered storage assets: `0` within `60.0` minutes; names ``
- Active storage-referencing processes: `0` total; `0` unregistered assets affected; names ``
- Unregistered storage review queue: `6` records; `0` open gates; `0` missing review records
- Planned not-installed concrete database assets: `0`
- Deferred database decisions: `17`
- Deferred source-candidate records: `16`
- Database source provenance classes: `{'DEFERRED_SOURCE_CANDIDATE_RECORDED': 16, 'DEFERRED_SOURCE_NOTE_RECORDED': 1, 'LOCAL_SOURCE_BUNDLE_ONLY': 1, 'REMOTE_SOURCE_RECORDED': 8, 'SOURCE_NOTE_RECORDED': 2}`
- Database reuse/terms classes: `{'LICENSE_RECORDED': 1, 'REUSE_REVIEW_REQUIRED': 27}`
- Paper reproduction candidates: `3`; selected download `0.0` GB
- Publication reproduction records: `19` total; `17` completed; `0` runnable
- Publication runnable download: `0.0` GB
- Publication status counts: `{'PASS_WITH_LIMITATIONS': 17, 'BLOCKED': 1, 'NEEDS_TRIAGE': 1}`
- Publication code-screening counts: `{'CODE_AVAILABLE': 3, 'DOC_ONLY': 3, 'NO_CODE_FOUND': 13}`
- Real project readiness records: `1`
- Real project blueprint PASS records: `1` of `1`
- Real project methods checklist ready records: `1` of `1`
- Real project methods checklist open gates: `0`
- Real project methods checklist missing audits: `0`
- Real project run-manifest rows: `6`
- Real project pending assertion rows: `0`
- Real project completed runs with pending assertions: `0`
- Real project completed asserted runs with missing assertion output: `0`
- Real project run-manifest missing reporting gates: `0`
- Metadata contexts inventoried: `11`
- Samplesheets inventoried: `39`
- Missing concrete samplesheet path references: `0`
- Missing template/gated samplesheet path references: `4`
- Approval-gated cleanup candidates: `108`
- Consolidated cleanup candidate records: `110`
- Cleanup candidates by source: `{'metadata_inventory': 3, 'pipeline_tools': 82, 'result_provenance': 3, 'shared_databases': 2, 'work_cache': 20}`
- Cleanup candidates by approval stage: `{'OWNER_REVIEW_REQUIRED': 82, 'REVIEW_REQUIRED': 28}`
- Unique cleanup filesystem paths: `25` / `146.302` GB
- Approval-ready unique cleanup filesystem paths: `0` / `0` GB
- Approval-ready cleanup size: `0` GB across `0` records
- Work-cache review-only listed size: `119.271` GB
- Cleanup size subtotal note: `source subtotals are not additive; shared_databases and database_symlink_plan can describe the same database candidates, and Docker tag sizes are not included as numeric GB`
- Unique cleanup path note: `deduplicated by absolute filesystem path using the largest numeric size for repeated paths; excludes Docker tags and other non-path identifiers`
- Errors: `0`
- Warnings: `5`

## Objective Evidence Matrix

This matrix maps the long-running workspace objective to current evidence. A ready or gated row is not a claim that every possible metagenomics tool or database is installed.

| Objective requirement | Current evidence | State | Next gate |
| --- | --- | --- | --- |
| Audit current tools, pipelines, databases, results, metadata, and reproduction evidence | `11` source audits; max audit age `49.4` minutes; `0` roll-up errors. | `CURRENT_WITH_LIMITATIONS` | Refresh audits 40, 28, 36, 29, 30, 31, 34, 16, 07, 11, 37, 32, and 33 before new claims. |
| Expose future-agent route, database, and task handoff | Future-agent readiness `PASS`; `3` matrices; `49` rows; `28` ready/gated rows; errors/warnings `0`/`0`. | `PASS` | Use quickstart, capability matrices, and the no-download handoff before expanding setup. |
| Preserve publication/reproduction evidence | `19` publication records; `17` completed records; `3` paper-manifest candidates. | `CURRENT_WITH_LIMITATIONS` | Use reproduction manifests and reports before adding new publication candidates or downloads. |
| Preserve manuscript/reporting defensibility | Reporting checklist `docs/manuscript_reporting_checklist.md` is `AVAILABLE_REVIEW_GATE`; `1` of `1` real-project methods checklists are ready with `0` open gates; completed real-project runs with pending assertions `0` and missing assertion outputs `0`. | `REVIEW_GATE_PRESENT` | Use the checklist and run-manifest assertion/reporting gates before manuscript-style claims, publication-ready summaries, or downstream methods text. |
| Move toward `/mnt/storage/db` as shared database root | `9` verified storage databases at `/mnt/storage/db`; `6` unregistered storage assets need review, including `0` recently modified, `0` with active process evidence, and `0` review-queue open gates; storage usage `602.871` GB. | `PARTIAL_VERIFIED_STORAGE` | Optional duplicate database symlink cleanup requires explicit approval; unregistered storage roots need source/version/reuse/owner/stability review before use or cleanup; new databases require project or validation justification. |
| Keep validated nf-core routes usable | `4` of `4` routes usable with documented limitations. | `PASS_WITH_LIMITATIONS` | Keep route claims limited until primary validations and project-specific database choices are stronger. |
| Document database and tool decisions | Source classes `{'DEFERRED_SOURCE_CANDIDATE_RECORDED': 16, 'DEFERRED_SOURCE_NOTE_RECORDED': 1, 'LOCAL_SOURCE_BUNDLE_ONLY': 1, 'REMOTE_SOURCE_RECORDED': 8, 'SOURCE_NOTE_RECORDED': 2}`; reuse classes `{'LICENSE_RECORDED': 1, 'REUSE_REVIEW_REQUIRED': 27}`; `17` deferred decisions. | `GATED_AND_DOCUMENTED` | Fill biological reason, input, output, source, size, reuse, and limitation before staging deferred resources. |
| Preserve metadata/samplesheet reproducibility | `11` metadata contexts; `39` samplesheets; `0` concrete missing path refs. | `CONCRETE_PATHS_READY` | Treat `4` template/gated missing refs as manual gates, not broken real inputs. |
| Identify removable artifacts without deleting user data | `108` approval-gated candidates inventoried; consolidated cleanup index has `110` records and `25` unique filesystem paths; approval-ready unique path cleanup is `0` GB across `0` paths, while work-cache review-only candidates list `119.271` GB. | `INVENTORIED_APPROVAL_GATED` | Do not move, delete, prune, or replace anything without the approval boundary in the cleanup packet. |
| Avoid unnecessary downloads and runs | Install posture `BOUNDED_NFCORE_READY_WITH_DEFERRED_INSTALL_GATES`; large database gate `project_blueprint_or_validation_plan_required`. | `DEFERRED_BY_DESIGN` | Start from project blueprint or validation plan; prefer refresh/audit over installing another resource. |

## Installation Posture

This section is the overengineering check. The workspace should make validated metagenomics easier to run and review, not become a full offline mirror of every database and tool.

| Area | Current stance | Evidence | Practical rule |
| --- | --- | --- | --- |
| Pipeline routes | `BOUNDED_READY` | `4` of `4` nf-core routes are usable with documented limitations. | Use the wrappers and pinned versions; do not add alternate pipelines before a project needs them. |
| Shared databases | `PARTIAL_VERIFIED_STORAGE` | `9` verified storage databases, `6` unregistered storage assets (`0` recently modified; `0` with active process evidence; `0` review gates open), and `17` deferred database decisions. | Use existing `/mnt/storage/db` assets only when they answer the question, are documented, and are not still changing; fill source, size, reuse, input, output, and limitation fields before adding more or using unregistered roots. |
| Large optional resources | `DEFERRED_BY_DESIGN` | Source classes: `{'DEFERRED_SOURCE_CANDIDATE_RECORDED': 16, 'DEFERRED_SOURCE_NOTE_RECORDED': 1, 'LOCAL_SOURCE_BUNDLE_ONLY': 1, 'REMOTE_SOURCE_RECORDED': 8, 'SOURCE_NOTE_RECORDED': 2}`; reuse classes: `{'LICENSE_RECORDED': 1, 'REUSE_REVIEW_REQUIRED': 27}`. | Do not add, update, or select GTDB-Tk, CheckM/CheckM2, BUSCO, CAT, CARD/RGI, DeepARG, antiSMASH, HUMAnN, or similar resources without a project blueprint or validation plan; already-staged resources still need project-specific selection before interpretation. |
| Metadata and samplesheets | `CONCRETE_PATHS_READY` | `0` concrete missing path refs; `4` template/gated missing path refs. | Treat template or `needs-local-db` placeholders as gates, not broken project inputs; run audit 34 before interpretation or cleanup. |
| Manuscript/reporting claims | `REVIEW_GATE_PRESENT` | Checklist `docs/manuscript_reporting_checklist.md`; `1` of `1` real-project methods checklists ready; `0` checklist open gates; `0` completed-run pending assertion gates; `0` missing run-manifest reporting gates. | Do not write methods, publication-ready summaries, or broad readiness claims until checklist evidence and run-manifest assertion/reporting gates are reviewed. |
| Cleanup | `APPROVAL_GATED` | `108` approval-gated cleanup candidates are inventoried; `0` records / `0` GB are approval-ready database symlink actions. | Review generated packets and ask for explicit approval; never delete user data or caches automatically. |

## Warning Interpretation

Warnings in this roll-up are reviewer gates, not automatic installation or cleanup triggers. Treat `Errors` greater than zero as blockers. Treat warning-only rows as prompts to inspect the named source audit and keep route claims limited.

| Signal | Current value | Interpretation | Required response |
| --- | ---: | --- | --- |
| Errors | `0` | `0` means no blocking consolidation failure was found. | Fix errors before launch, cleanup, database download, or route-readiness claims. |
| Warnings | `5` | Warnings usually mean cleanup candidates, compatibility evidence, deferred database choices, or template/gated placeholders. | Do not convert warnings into tool/database installs; refresh or inspect the source audit named in Issues. |
| Cleanup candidates | `108` | Inventory only. Approval-ready subset: `0` records / `0` GB, de-duplicated to `0` filesystem paths / `0` GB; work-cache review-only listed size: `119.271` GB. | Use generated approval packets and require explicit user approval before action. |
| Deferred databases | `17` | Intentional non-installs until a project blueprint or validation plan proves need. | Record source URL, size, reuse terms, biological reason, input, output, and limitation before staging. |
| Unregistered storage assets | `6` | Present under `/mnt/storage/db` but not represented by concrete manifest records; `0` modified within `60.0` minutes; `0` have active process evidence; review queue has `0` open gates. | Review source, version/build, checksum, reuse terms, owner, biological reason, limitation, and modification stability before use, cleanup, or verified status. |

## Source Audits

| Source | Status | Timestamp UTC | Age min | Freshness | Errors | Warnings | Cleanup candidates | Refresh command |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: | --- |
| Future-agent readiness audit | `PASS` | `2026-07-06T12:19:12+00:00` | 0.0 | `CURRENT` | 0 | 0 | 0 | `python3 09_scripts/40_audit_future_agent_readiness.py --json` |
| Shared database audit | `PASS_WITH_LIMITATIONS` | `2026-07-06T12:19:10+00:00` | 0.1 | `CURRENT` | 0 | 1 | 0 | `python3 09_scripts/28_audit_shared_databases.py --json` |
| External phage storage status | `PASS` | `2026-07-06T12:19:12+00:00` | 0.0 | `CURRENT` | 0 | 0 | 0 | `python3 09_scripts/37_write_external_phage_storage_status.py --json` |
| Work-cache reference audit | `PASS` | `2026-07-06T11:29:51+00:00` | 49.4 | `CURRENT` | 0 | 0 | 20 | `python3 09_scripts/29_audit_work_cache_references.py --json` |
| Pipeline/tool readiness audit | `PASS_WITH_LIMITATIONS` | `2026-07-06T11:29:51+00:00` | 49.4 | `CURRENT` | 0 | 2 | 82 | `python3 09_scripts/30_audit_pipeline_tool_readiness.py --json` |
| Shared database symlink cleanup plan | `PASS` | `2026-07-06T11:29:49+00:00` | 49.4 | `CURRENT` | 0 | 0 | 0 | `python3 09_scripts/31_plan_shared_database_symlink_cleanup.py --json` |
| Result/provenance inventory | `PASS_WITH_LIMITATIONS` | `2026-07-06T11:29:53+00:00` | 49.3 | `CURRENT` | 0 | 3 | 3 | `python3 09_scripts/32_audit_result_provenance_inventory.py --json` |
| Metadata/samplesheet inventory | `PASS` | `2026-07-06T11:29:49+00:00` | 49.4 | `CURRENT` | 0 | 0 | 3 | `python3 09_scripts/34_audit_metadata_samplesheet_inventory.py --json` |
| MAG candidate registry audit | `PASS` | `2026-07-06T12:19:10+00:00` | 0.1 | `CURRENT` | 0 | 0 | 0 | `python3 09_scripts/16_mag_candidate_audit.py --json` |
| Paper reproduction audit | `PASS` | `2026-07-06T12:19:07+00:00` | 0.1 | `CURRENT` | 0 | 0 | 0 | `python3 09_scripts/07_paper_reproduction_audit.py --json` |
| Publication reproduction registry audit | `PASS` | `2026-07-06T12:19:07+00:00` | 0.1 | `CURRENT` | 0 | 0 | 0 | `python3 09_scripts/11_publication_reproduction_registry.py --json` |

## Reproduction Evidence

This section summarizes existing bounded paper and publication reproduction evidence. It is not permission to download the next runnable dataset without the usual blueprint, disk, source, and reuse gates.

| Evidence | Status | Records | Completed | Runnable | Bounded download GB | Status detail | Code screening | Source |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| `paper_reproduction_manifest` | `PASS` | 3 |  |  | 0.0 | `candidate;ready;running` | `` | `/home/ai-pc/Work/Bioinformatics/metagenome/01_metadata/_paper_reproduction/paper_reproduction_manifest.tsv` |
| `publication_reproduction_registry` | `PASS` | 19 | 17 | 0 | 0.0 | `{"BLOCKED": 1, "NEEDS_TRIAGE": 1, "PASS_WITH_LIMITATIONS": 17}` | `{"CODE_AVAILABLE": 3, "DOC_ONLY": 3, "NO_CODE_FOUND": 13}` | `/home/ai-pc/Work/Bioinformatics/metagenome/01_metadata/_publication_reproduction/publication_reproduction_registry.tsv` |

## Route Readiness

| Route | Status | Pinned | Best validation | Basis | Biological reports | Caveat | Next action |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| `taxprofiler` | `PASS_WITH_LIMITATIONS` | `2.0.0` | `PASS 2.0.0 (compatibility)` | `PRIMARY_VERSION_PASS_FROM_COMPATIBILITY_RECORD` | 3 | Operational pin is backed by a compatibility validation record; see docs/technical_validation_blockers.md for the original blocker and promotion context. | Use route-specific project and biological gates before interpretation; do not install extra tools or databases by default. |
| `mag` | `PASS_WITH_LIMITATIONS` | `5.4.2` | `PASS 5.4.2 (compatibility)` | `PINNED_VERSION_COMPATIBILITY_PASS` | 4 | Official primary technical validation did not fully pass, but a bounded compatibility run passed for the same pinned release. This proves technical execution only, not biological accuracy. | Keep PASS_WITH_LIMITATIONS; rerun primary validation only after the documented blocker is resolved, and do not install databases solely to silence this warning. |
| `ampliseq` | `PASS_WITH_LIMITATIONS` | `2.17.0` | `PASS 2.17.0 (compatibility)` | `PRIMARY_VERSION_PASS_FROM_COMPATIBILITY_RECORD` | 4 | Operational pin is backed by a compatibility validation record; see docs/technical_validation_blockers.md for the original blocker and promotion context. | Use route-specific project and biological gates before interpretation; do not install extra tools or databases by default. |
| `funcscan` | `PASS_WITH_LIMITATIONS` | `3.0.0` | `PASS 3.0.0 (compatibility)` | `PINNED_VERSION_COMPATIBILITY_PASS` | 2 | Official primary technical validation did not fully pass, but a bounded compatibility run passed for the same pinned release. This proves technical execution only, not biological accuracy. | Keep PASS_WITH_LIMITATIONS; rerun primary validation only after the documented blocker is resolved, and do not install databases solely to silence this warning. |

## Database Position

| Database | Route | Readiness | Source class | Reuse class | Target exists | Target size GB | Next action |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| `kraken2_bracken_pluspf_16_2026_02_26` | `taxprofiler` | `VERIFIED_STORAGE` | `REMOTE_SOURCE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 26.684 | Use storage-backed workspace symlink for bounded first-pass taxprofiler runs; keep rollback backup unless explicit cleanup approval removes it later. |
| `kraken2_zymobiomics_d6306_positive_control_v2` | `mock_validation` | `VERIFIED_STORAGE` | `LOCAL_SOURCE_BUNDLE_ONLY` | `REUSE_REVIEW_REQUIRED` | `True` | 0.347 | Use storage-backed workspace symlink for Zymo D6306 mock validation only; keep rollback backup unless explicit cleanup approval removes it later. |
| `amrfinderplus_2025_07_16_1` | `funcscan` | `VERIFIED_STORAGE` | `REMOTE_SOURCE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 0.231 | Use this stable symlink for AMRFinderPlus-enabled funcscan only when project biological questions justify AMR screening; no cleanup needed for source work path until broader work-cache review. |
| `gtdbtk` | `mag` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 93.582 | Select GTDB-Tk R232 for MAG/genome taxonomy only when project biology requires taxonomy/placement; do not treat taxonomy as quality scoring |
| `checkm2_or_checkm` | `mag` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 2.871 | Select CheckM2 for modern MAG QC or CheckM1 only for compatibility; do not run both without an interpretation plan |
| `busco_lineages` | `mag` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 0.1 | Use staged bacteria_odb12_current or archaea_odb12_current only when broad prokaryotic BUSCO support is selected; choose and document narrower lineages after taxonomy/sample context justifies them |
| `cat_database` | `mag` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only if project interpretation requires CAT/BAT taxonomy |
| `kraken2_bracken_larger_or_specialized_db` | `taxprofiler` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only after project blueprint reviews sample type, read length, unclassified fraction, contaminants, and publication needs |
| `metaphlan_chocophlan` | `taxprofiler` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_NOTE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 37.485 | Use only when marker-based profiling answers the biological question or matches a reproduction target; use the concrete Jan 2025 row and storage database sheet for commands. |
| `humann_chocophlan_uniref` | `functional_profiling_humann` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Do not download by default; first choose whether a project needs read-level functional profiling rather than contig/MAG funcscan, select HUMAnN runtime/container, resolve classic versus v4_alpha database generation, choose UniRef90/50 or EC-filtered scope, and record checksums/sizes before staging. |
| `kaiju_protein_database` | `taxprofiler` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only if project QC shows nucleotide databases are insufficient and protein-level calls are biologically interpretable |
| `centrifuge_nt_or_custom_index` | `taxprofiler` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only for project-specific comparison, runtime, or database reasons documented in the blueprint |
| `silva_amplicon_reference` | `ampliseq` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select for bacterial/archaeal 16S or selected rRNA-marker projects after primer/region review |
| `unite_its_reference` | `ampliseq` | `VERIFIED_STORAGE` | `REMOTE_SOURCE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 0.024 | Use this cache only when a fungal ITS project or reproduction target selects UNITE-fungi 10.0 through nf-core/ampliseq; do not redownload for the completed rabbit ITS record. |
| `pr2_18s_reference` | `ampliseq` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only for eukaryotic 18S projects after marker and expected clade review |
| `midori_co1_reference` | `ampliseq` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only for CO1/metabarcoding projects after primer and target group review |
| `card_rgi` | `funcscan` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only when the project asks CARD-specific AMR questions or reproduces CARD/RGI claims |
| `deeparg_database` | `funcscan` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only when DeepARG is biologically justified or manuscript-comparable |
| `antismash_bgc_databases` | `funcscan` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only when the project asks a BGC/natural-product question and assemblies are suitable |
| `amp_screening_databases` | `funcscan` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only after defining AMP interpretation thresholds and whether candidates need downstream validation |
| `abricate_auxiliary_dbs` | `funcscan` | `DEFERRED_UNTIL_PROJECT_NEED` | `DEFERRED_SOURCE_CANDIDATE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `False` | None | Select only when the project has a specific virulence/plasmid/auxiliary gene question and thresholds are documented |
| `greengenes2_dada2_2024_09` | `ampliseq` | `VERIFIED_STORAGE` | `REMOTE_SOURCE_RECORDED` | `LICENSE_RECORDED` | `True` | 0.064 | Use for BMC modern ASV taxonomy through run_003 outputs; do not call labels strict manuscript-comparable legacy Greengenes OTU reproduction. |
| `checkm_legacy_2015_01_16` | `mag` | `REVIEW` | `SOURCE_NOTE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 1.662 | Use only when CheckM1 compatibility is explicitly selected; otherwise prefer planned CheckM2 source-confirmed database for modern MAG QC. |
| `abricate_legacy_abricate_env` | `funcscan` | `REVIEW` | `SOURCE_NOTE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 0.063 | Use as a local candidate only after selecting specific subdatabases and reviewing their source/version/terms; do not treat as RGI/CARD readiness. |
| `busco_odb12_prokaryote_lineages` | `mag` | `VERIFIED_STORAGE` | `REMOTE_SOURCE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 0.1 | Use /mnt/storage/db/busco/odb12_2026_05_22/bacteria_odb12_current or archaea_odb12_current when BUSCO is selected; prefer narrower lineages after taxonomy is known. |
| `checkm2_v1_1_0` | `mag` | `VERIFIED_STORAGE` | `REMOTE_SOURCE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 2.871 | Use /mnt/storage/db/checkm2/v1.1.0/current or /mnt/storage/db/checkm2/v1.1.0/current_dmnd when CheckM2 is selected; prefer the pipeline or container runtime rather than linking host executables into runs. |
| `gtdbtk_r232` | `mag` | `VERIFIED_STORAGE` | `REMOTE_SOURCE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 93.582 | Use /mnt/storage/db/gtdbtk/r232/current as GTDBTK_DATA_PATH only when GTDB-Tk is selected; use GTDB-Tk 2.7.2+ or another runtime documented as compatible with the R232 pre-sketched Skani layout. |
| `metaphlan_mpa_vjan25_chocophlansgb_202503` | `taxprofiler` | `VERIFIED_STORAGE` | `REMOTE_SOURCE_RECORDED` | `REUSE_REVIEW_REQUIRED` | `True` | 37.485 | Use the storage database sheet only after a project blueprint/database decision selects MetaPhlAn; the Zymo D6306 route-compatibility check is asserted at 08_reports/mock_validation/zymo_d6306_metaphlan_mpa_vjan25_route_assertion.md; real projects still need project-specific output review before interpretation. |

## Deferred Database Gates

These are intentional non-installs. Do not download them until a project blueprint or validation plan fills the required source, size, reuse, input, output, and limitation evidence.

| Database | Route | Biological reason | Input required | Interpreted output | Expected disk | Source/reuse state |
| --- | --- | --- | --- | --- | --- | --- |
| `gtdbtk` | `mag` | Genome taxonomy for recovered MAGs | Recovered MAG/bin FASTA with sufficient quality for taxonomy | GTDB taxonomy and placement for bins/MAGs | GTDB-Tk R232 observed 151G in storage; archive 60,806,405,195 bytes plus extracted release232 data | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: GTDB-Tk install/reference-data docs https://ecogenomics.github.io/GTDBTk/installing/index.html; GTDB data releases https://data.gtdb.ecogenomic.org/releases/; exact staged row is gtdbtk_r232; Review GTDB and GTDB-Tk citation/terms before publication or redistribution; cite GTDB-Tk and GTDB R232. |
| `checkm2_or_checkm` | `mag` | Completeness and contamination estimates for recovered MAGs | Recovered MAG/bin FASTA | MAG completeness and contamination screening metrics | CheckM2 v1.1.0 observed 4.5G in storage; CheckM1 source tree remains 1.7G at existing local source | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: CheckM2 GitHub/database docs https://github.com/chklovski/CheckM2; CheckM2 current reference database Zenodo https://zenodo.org/record/14897628; exact staged CheckM2 row is checkm2_v1_1_0; exact linked CheckM1 row is checkm_legacy_2015_01_16; CheckM2 database record is CC-BY-4.0 per Zenodo metadata and CheckM2 software is GPL-3.0 per GitHub; CheckM1 upstream terms still require review before publication reuse |
| `busco_lineages` | `mag` | Lineage-specific completeness support | Assembly, bin, MAG, or predicted genes with a justified lineage choice | BUSCO single-copy marker completeness/duplication | Broad staged row busco_odb12_prokaryote_lineages is 0.164 GiB; additional lineage disk use is lineage-dependent and must be recorded before download | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: BUSCO user guide and lineage download options https://busco.ezlab.org/busco_userguide.html; exact staged broad row is busco_odb12_prokaryote_lineages; Review BUSCO lineage dataset terms and cite the corresponding BUSCO dataset/paper before publication use; keep lineage choice biologically justified. |
| `cat_database` | `mag` | Contig/bin taxonomic annotation when selected over or alongside GTDB-Tk | Contig FASTA or bin FASTA plus selected CAT/BAT workflow inputs | CAT/BAT taxonomy calls | TBD before download; CAT/BAT databases are protein/taxonomy databases and may be large, especially NCBI nr-derived builds | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: CAT_pack GitHub database docs https://github.com/MGXlab/CAT_pack; prebuilt CAT_pack files http://tbb.bio.uu.nl/tina/CAT_pack_prepare/; GTDB downloads https://gtdb.ecogenomic.org/downloads; Review CAT_pack license plus NCBI nr or GTDB component terms before staging; cite CAT/BAT and selected database components. |
| `kraken2_bracken_larger_or_specialized_db` | `taxprofiler` | Broader or sample-specific k-mer taxonomic profiling when PlusPF-16 is biologically insufficient | Shotgun short-read FASTQ; Bracken database must match read length | Kraken2 taxonomic assignments and Bracken abundance estimates from a selected larger/specialized database | varies by index; 2026-02-26 examples include Standard 74.7 GB archive/96.8 GB index, PlusPF 79.8/103.4, core_nt 245.8/316.2, GTDB v226 500.9/644.0; select in project blueprint | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: Ben Langmead Kraken2/Bracken index zone https://benlangmead.github.io/aws-indexes/k2; Kraken2 manual https://github.com/DerrickWood/kraken2/wiki/Manual; Bracken https://github.com/jenniferlu717/Bracken; Review index/component terms before publication or redistribution; cite Kraken2, Bracken, index build/source page, and component databases such as RefSeq/GTDB/core_nt. |
| `metaphlan_chocophlan` | `taxprofiler` | Marker-based species profiling for projects where MetaPhlAn interpretation is preferred or manuscript-comparable | Shotgun metagenomic FASTQ | MetaPhlAn clade marker relative abundance profile | 75G staged total for the verified Jan 2025 database; exact concrete row is metaphlan_mpa_vjan25_chocophlansgb_202503 | OFFICIAL_SOURCE_STAGED 2026-07-04: exact source and Bowtie2 archives recorded in concrete row metaphlan_mpa_vjan25_chocophlansgb_202503; Review MetaPhlAn/biobakery and database distribution terms; cite MetaPhlAn and exact marker database index; keep database version consistent across samples. |
| `humann_chocophlan_uniref` | `functional_profiling_humann` | Read-level microbial gene-family and pathway profiling when project biology asks for functional potential from shotgun reads | Shotgun metagenomic FASTQ with sufficient depth and an appropriate taxonomic context | HUMAnN gene-family, pathway, reaction, and stratified abundance tables | classic docs list about 16.4 GB ChocoPhlAn full plus 20.7 GB UniRef90 DIAMOND or 6.9 GB UniRef50 DIAMOND before temp/output overhead; current v4_alpha archive sizes and extracted sizes must be measured before staging | OFFICIAL_SOURCE_SCREENED 2026-07-04: HUMAnN docs https://github.com/biobakery/humann; current downloader https://raw.githubusercontent.com/biobakery/humann/master/humann/tools/humann_databases.py; current master links include https://huttenhower.sph.harvard.edu/humann_data/chocophlan/chocophlan.v4_alpha.tar.gz, https://huttenhower.sph.harvard.edu/humann_data/uniprot/uniref_ec_filtered/uniref90_annotated_v4_alpha_ec_filtered.tar.gz, and https://huttenhower.sph.harvard.edu/humann_data/full_mapping_v4_alpha.tar.gz; HUMAnN software is MIT; database/component reuse still REUSE_REVIEW_REQUIRED before staging or publication use, especially ChocoPhlAn, UniRef/UniProt, MetaCyc-derived mapping, and redistribution terms; cite HUMAnN and exact database builds; do not mix database versions. |
| `kaiju_protein_database` | `taxprofiler` | Protein-level taxonomic classification for divergent communities or when nucleotide k-mer profiling is insufficient | Shotgun metagenomic FASTQ | Kaiju taxonomic assignments from translated reads | source/index dependent; Kaiju docs recommend at least 500 GB free for kaiju-makedb and list high RAM needs for larger protein indexes | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: Kaiju GitHub database/index docs https://github.com/bioinformatics-centre/kaiju; prebuilt indexes https://bioinformatics-centre.github.io/kaiju/downloads.html; Review Kaiju software license and selected source database terms such as NCBI RefSeq/nr, proGenomes, or RVDB before staging; cite Kaiju and source database. |
| `centrifuge_nt_or_custom_index` | `taxprofiler` | Alternative taxonomic profiling when Centrifuge is required by a manuscript or project comparison | Shotgun metagenomic FASTQ | Centrifuge taxonomic assignments and abundance-like summaries | provided historical indexes include 5.4-7.9 GB bacterial/archaeal/viral/human and 64 GB nt compressed; project-built indexes require source-size audit before staging | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: Centrifuge manual/indexes https://ccb.jhu.edu/software/centrifuge/manual.shtml; CCB indexes ftp://ftp.ccb.jhu.edu/pub/infphilo/centrifuge/data/; Review Centrifuge software/index and component database terms; cite Centrifuge and selected index/source database; note older provided index dates if used. |
| `silva_amplicon_reference` | `ampliseq` | Marker-appropriate 16S/18S amplicon taxonomy | Amplicon ASVs/sequences with documented marker, primers, and trimming state | SILVA taxonomic labels for amplicon features | TBD before download; depends on SILVA release, SSU/LSU selection, and DADA2/QIIME2/classifier format | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: SILVA release/archive and files https://www.arb-silva.de/documentation/release-1381/; SILVA archive https://www.arb-silva.de/no_cache/download/archive/; Review SILVA license/terms for selected release and classifier format before staging; cite SILVA release and classifier/training method. |
| `pr2_18s_reference` | `ampliseq` | Eukaryotic 18S amplicon taxonomic classification | 18S amplicon ASVs/sequences with documented primers and target region | PR2 taxonomic labels for eukaryotic amplicon features | TBD before download; depends on PR2 format such as DADA2/QIIME2/BLAST and selected release | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: PR2 database home/downloads https://pr2-database.org/; PR2 GitHub releases https://github.com/pr2database/pr2database/releases; Review PR2 release license/terms and cite PR2/reference release before staging; record selected format and marker region. |
| `midori_co1_reference` | `ampliseq` | CO1/metabarcoding taxonomic classification | CO1 or related metazoan/barcoding amplicon ASVs/sequences with documented primers | MIDORI taxonomic labels for CO1/barcoding features | TBD before download; depends on MIDORI2 gene marker, format, and with/without ambiguous species-description set | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: MIDORI2 home/downloads https://www.reference-midori.info/; Review MIDORI2 terms for selected release/format before staging; cite MIDORI2 and exact GenBank release-derived build. |
| `card_rgi` | `funcscan` | CARD/RGI antimicrobial resistance interpretation when AMRFinderPlus is insufficient or manuscript-comparable | Contigs, genes, MAGs, or reads supported by the selected RGI/funcscan mode | CARD/RGI resistance ontology and AMR gene predictions | TBD before download; CARD/RGI database files are smaller than broad taxonomic databases but must be version-pinned and checksum-recorded | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: CARD download page https://card.mcmaster.ca/download; CARD latest ontology endpoint https://card.mcmaster.ca/latest/ontology; RGI GitHub https://github.com/arpcard/rgi; CARD download page states commercial use/reproduction is prohibited without written permission except listed ontologies under CC-BY 4.0; review terms before staging and cite CARD/RGI release. |
| `deeparg_database` | `funcscan` | DeepARG ARG prediction when its model/database is specifically justified | Reads, contigs, or predicted genes supported by the selected DeepARG mode | DeepARG ARG class and gene predictions | TBD before download; model/database bundle size and cache path must be recorded before staging | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: DeepARG GitHub modern runtime https://github.com/gaarangoa/deeparg; Hugging Face model bundle candidate https://huggingface.co/gaarangoa/deeparg; DeepARG code is MIT per GitHub, but README says to review commercial restrictions of databases used during mining including CARD, ARDB, and UniProt; record model/database terms before staging. |
| `antismash_bgc_databases` | `funcscan` | Biosynthetic gene cluster screening from contigs or MAGs | Assembly contigs or MAG/bin FASTA with sufficient contiguity for BGC interpretation | antiSMASH/BGC region annotations and cluster categories | antiSMASH docs list full Docker image with included databases as about 9 GB; standalone-lite requires separate PFAM/ClusterBlast databases; record selected mode before staging | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: antiSMASH install/database docs https://docs.antismash.secondarymetabolites.org/install/; releases https://dl.secondarymetabolites.org/releases/; Review antiSMASH and bundled database terms, including PFAM/ClusterBlast and optional MEME license constraints, before staging; cite antiSMASH version and selected modules. |
| `amp_screening_databases` | `funcscan` | Antimicrobial peptide screening when the project asks an AMP discovery or comparison question | Predicted proteins, contigs, or MAG-derived proteins supported by selected AMP tools | AMP candidate predictions and scores/classes from selected database/model | TBD before download; depends on AMP tool/database choice and whether structure/activity/patent subsets are staged | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: DRAMP database/download home https://dramp.cpu-bioinfor.org/; nf-core/funcscan AMP/AMPcombi docs should be checked before launch; DRAMP states CC-BY 4.0 access/use with citation, but patent AMP data may require authorization; review selected AMP database/tool terms before staging. |
| `abricate_auxiliary_dbs` | `funcscan` | Targeted auxiliary gene screening such as virulence, plasmid, or niche databases | Contigs or MAG/bin FASTA suitable for sequence-similarity screening | Database-specific gene hit tables from selected ABRicate-compatible resources | TBD before download/update; ABRicate bundled nucleotide databases are typically modest but each selected database version/date must be recorded | OFFICIAL_SOURCE_CANDIDATE_RECORDED 2026-07-01: ABRicate GitHub/database docs https://github.com/tseemann/abricate; selected upstream database pages such as NCBI AMRFinderPlus, CARD, ResFinder, VFDB, PlasmidFinder, MEGARes; ABRicate is GPL-2.0; cite ABRicate plus each selected upstream database and review each database license/terms before staging or publishing. |

## Project Readiness

| Project | Class | Blueprint | Methods rows | Methods open gates | Run rows | Assertion status counts | Completed assertion gaps | Reporting gate gaps | Readiness | Rows | Eligible routes | Issues |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: | --- | ---: | --- | ---: |
| `_blueprint_demo` | `demo_or_example` | `WARN` | 12 | 6 | 4 | `{"pending": 4}` | 0 | 0 | `FAIL` | 0 |  | 1 |
| `_intake_smoke` | `demo_or_example` | `` |  |  |  | `` | 0 |  | `FAIL` | 0 |  | 1 |
| `bmc_abx_cbm_colitis_2024` | `real_project` | `PASS` | 17 | 0 | 6 | `{"not_applicable": 3, "pass": 3}` | 0 | 0 | `PASS` | 30 | ampliseq:30 | 0 |
| `project_a` | `demo_or_example` | `` |  |  |  | `` | 0 |  | `FAIL` | 2 |  | 4 |

## Approval Gates

| Gate | Candidates | Scope | Next action |
| --- | ---: | --- | --- |
| `duplicate_workspace_databases` | 0 | see shared_database_cleanup_candidates.tsv | use the shared database symlink cleanup plan; do not execute without explicit user approval |
| `prepared_database_symlink_cleanup` | 0 | 0 GB ready | execute generated cleanup script only after explicit approval, then rerun the full non-destructive workspace state refresh |
| `work_cache_review` | 20 | work cache 174.619 GB; durable refs 1; storage-promoted refs 1; non-reusable refs 2 | preserve durable references, note verified storage-promoted and documented non-reusable sources, and review resume needs before cache cleanup |
| `docker_review` | 82 | 46 unique image IDs | review unrelated-project images; do not run global docker prune |
| `result_root_review` | 3 | 0.0 GB cleanup candidates; 187.137 GB inventoried under 07_results | review report and command provenance before moving or deleting results |
| `metadata_samplesheet_review` | 3 | 11 metadata contexts and 39 samplesheets inventoried | review metadata, raw roots, samplesheets, and readiness reports before removing demo/example scaffolding |

## Next Actions

- `1` `state_refresh`: Run audits 40, 28, 36, 29, 30, 31, 34, 16, 07, 11, 37, 32, and 33 before cleanup, tool install, database download, run launch, or route-readiness claims.
- `2` `operator_decision`: Current real-project gates are clean. If no new real inputs, validation claim, or reproduction target is active, stop after refresh; the next useful work is a project blueprint, documented validation/reproduction plan, or bounded pilot from existing command stubs, not broad database/tool installation.
- `3` `real_project_gate`: No remaining real-project blueprint/readiness WARN/FAIL gates are currently present.
- `4` `real_project`: For the next real dataset, create or audit a project blueprint, complete WARN gates, and start with a small taxprofiler or marker-appropriate pilot before MAG or funcscan.
- `5` `databases`: Do not download, update, or select large resources by default. GTDB-Tk R232, CheckM2 v1.1.0, broad BUSCO ODB12 lineages, and MetaPhlAn Jan 2025 are already staged, but still require project-specific selection before interpretation; CAT, CARD/RGI, DeepARG, antiSMASH, HUMAnN, larger Kraken2/Bracken, and other unstaged resources need a project blueprint or validation plan with biological question, input type, interpreted output, source URL, expected disk use, license/reuse terms, and known limitation.
- `6` `route_limitations`: Keep route claims at PASS_WITH_LIMITATIONS while primary validation pins rely on compatibility evidence.
- `7` `reporting`: Before manuscript-style or publication-ready claims, use docs/manuscript_reporting_checklist.md to verify metadata, commands, workflow versions, databases, QC, and limitations.

## Issues

- `WARN` `source_audit_has_limitations` `shared_databases`: Shared database audit status is PASS_WITH_LIMITATIONS; warnings=1; cleanup_candidates=0
- `WARN` `source_audit_has_cleanup_candidates` `work_cache`: Work-cache reference audit status is PASS with 20 cleanup candidates; inventory only, explicit approval required before any action
- `WARN` `source_audit_has_limitations` `pipeline_tools`: Pipeline/tool readiness audit status is PASS_WITH_LIMITATIONS; warnings=2; cleanup_candidates=82
- `WARN` `source_audit_has_limitations` `result_provenance`: Result/provenance inventory status is PASS_WITH_LIMITATIONS; warnings=3; cleanup_candidates=3
- `WARN` `source_audit_has_cleanup_candidates` `metadata_inventory`: Metadata/samplesheet inventory status is PASS with 3 cleanup candidates; inventory only, explicit approval required before any action

## Report Files

- JSON: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/comprehensive_workspace_readiness.json`
- Source audits TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/comprehensive_workspace_readiness_source_audits.tsv`
- Routes TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/comprehensive_workspace_readiness_routes.tsv`
- Databases TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/comprehensive_workspace_readiness_databases.tsv`
- Reproduction evidence TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/comprehensive_workspace_readiness_reproduction_evidence.tsv`
- Project readiness TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/comprehensive_workspace_readiness_project_readiness.tsv`
- Cleanup gates TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/comprehensive_workspace_readiness_cleanup_gates.tsv`
- Cleanup candidates TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/comprehensive_workspace_readiness_cleanup_candidates.tsv`
- Next actions TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/comprehensive_workspace_readiness_next_actions.tsv`
- Cleanup review packet: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/cleanup_review_packet.md`

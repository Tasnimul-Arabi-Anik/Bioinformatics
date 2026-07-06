# Operational Metagenomics Readiness Goal

Status: `ACTIVE_OPERATIONAL_READINESS`

The workspace build-out is complete as bounded readiness. The next goal is to use and maintain the workspace for real metagenomics work through existing nf-core wrappers, project blueprints, database-decision manifests, output assertions, and reporting gates.

## Operating Rule

Do not keep installing tools or databases for general comprehensiveness. Add or update a database, workflow version, helper, or cleanup action only when one of these is true:

- A real project blueprint records the biological question, input type, interpreted output, database/source version, disk impact, reuse terms, and limitation.
- A validation or publication-reproduction plan needs the resource to answer a documented claim.
- A refreshed audit reports a concrete blocker that cannot be resolved with existing assets.
- The user explicitly approves a cleanup packet for exact paths.

## First Action For Any Real Dataset

For every new or resumed real project:

```bash
bash 09_scripts/35_refresh_workspace_state.sh
bash 09_scripts/00_check_system.sh
python3 09_scripts/23_create_project_blueprint.py --project <project>
python3 09_scripts/24_audit_project_blueprint.py --project <project>
python3 09_scripts/05_project_readiness_audit.py --project <project>
```

After the user supplies or links real inputs and metadata, rerun readiness with samplesheet generation:

```bash
python3 09_scripts/05_project_readiness_audit.py --project <project> --write-samplesheets
```

Treat `FAIL` as blocking. Treat `WARN` as a manual biological/reporting gate. Do not run a pipeline from a generated samplesheet until path, route, database, and methods-checklist gates are resolved or explicitly accepted.
After any route run, execute the matching assertion command recorded in `06_runs/<project>/project_run_manifest.tsv` and keep interpretation blocked until the assertion output and reporting gate are reviewed.

## Default Route Order

- Shotgun FASTQ: start with a small `nf-core/taxprofiler` pilot using a project-selected database sheet. Use PlusPF-16 only as a bounded first-pass database when the project decision says it is sufficient.
- MAG recovery: start only after shotgun QC/taxprofiler supports assembly/binning and the project asks a genome-resolved question.
- Amplicon FASTQ: use `nf-core/ampliseq`; keep `--skip_taxonomy` for QC/ASV-only runs unless a marker-appropriate reference is selected.
- Contigs or bins: use `nf-core/funcscan` only when assembly/bin quality and the biological question justify functional screening.

## Reporting Gate

Before interpreting or writing manuscript-style output, read:

```text
docs/manuscript_reporting_checklist.md
docs/analysis_routes.md
08_reports/workspace_consolidation/comprehensive_workspace_readiness.md
```

Every interpreted result should have traceable metadata, command, workflow version, database decision, QC/output evidence, and limitations. Technical pipeline completion is not biological validation.

## Maintenance Rule

Run the full refresh before any route-readiness claim, database update, cleanup discussion, or project launch:

```bash
bash 09_scripts/35_refresh_workspace_state.sh
```

If no real project, validation claim, reproduction target, or approved cleanup is active, the correct action is to stop at the refreshed audit and avoid more setup.
The comprehensive roll-up `next_actions` table emits an `operator_decision` row when current real-project gates are clean; treat that row as the handoff rather than inventing new installation work.

## Expected Warning Classes

The current operational posture can be healthy while the comprehensive roll-up
is still `PASS_WITH_LIMITATIONS`. Do not treat these warning classes as default
work items:

- External phage-related storage roots under `/mnt/storage/db` are documented as
  `DOCUMENTED_EXTERNAL_DO_NOT_USE`; they are not metagenome workspace databases
  until a project blueprint or validation plan promotes them.
- `mag` and `funcscan` may use bounded compatibility validation as the best
  current technical evidence; do not install databases or change pins just to
  silence this warning.
- Demo, smoke-test, Docker, result-root, metadata, and work-cache cleanup
  candidates are inventory only unless an approval packet names exact paths and
  the user explicitly approves action.

When warnings match those classes and `error_count` is `0`, the practical next
step is a project blueprint, validation plan, or bounded pilot, not more
installation or cleanup.

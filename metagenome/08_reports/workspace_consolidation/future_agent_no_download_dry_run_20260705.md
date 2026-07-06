# Future-Agent No-Download Dry Run

Date: `2026-07-05`

Status: `PASS_WITH_EXPECTED_GATES`

Last refreshed: `2026-07-05T12:00:33+00:00`

## Decision

Do not change the current long-running goal. The workspace should remain focused
on practical nf-core-centered reuse, staged database provenance, project
blueprint gates, route assertions, and manuscript/reporting support. Expanding
the goal into more broad installation or more completed records would be
overengineering unless a real project, validation route, or named publication
claim needs the added resource.

## Scope

This dry run checked whether a future agent can start from the documented
entrypoints, choose existing helpers, and hit the correct project gates without
downloading data or launching a workflow.

No files were downloaded. No Nextflow pipeline was launched.

## Commands Run

```bash
python3 09_scripts/40_audit_future_agent_readiness.py --json
python3 09_scripts/24_audit_project_blueprint.py --project _blueprint_demo --json
python3 09_scripts/05_project_readiness_audit.py --project _blueprint_demo --json
```

The readiness command is expected to exit non-zero for `_blueprint_demo`,
because the demo has no sample rows and is not a runnable project.

## Evidence

| Check | Result | Interpretation |
| --- | --- | --- |
| Future-agent readiness audit | `PASS` | Quickstart, capability matrices, ready/gated references, and shortcut commands are internally linked and usable. |
| No-download handoff audit coverage | `PASS` | `09_scripts/40_audit_future_agent_readiness.py` now checks this report's required guardrails. |
| Shortcut matrix handoff rows | Present | `future_agent_task_shortcuts.tsv` includes the no-download handoff check, the `Choose next practical step` row, and expected demo gates. |
| `_blueprint_demo` blueprint audit | `WARN` | The blueprint scaffold exists but correctly flags unresolved route/database/methods decisions. |
| `_blueprint_demo` readiness audit | `FAIL` | Correctly blocks execution because `master_metadata.csv` has no project rows. |
| Route command stubs | Present | Launch stubs call readiness route assertions before wrappers and require selected database/reference inputs where relevant. |
| Assertion stubs | Present | Output assertions are recorded in the run manifest before interpretation. |

Future-agent readiness summary:

- Matrix count: `3`
- Matrix rows: `49`
- Ready or gated rows: `28`
- Errors: `0`
- Warnings: `0`

Blueprint audit summary:

- Status: `WARN`
- Workspace usage: `368` GB of `500` GB cap
- Checked files: `16`
- Run manifest rows: `4`
- Warnings: `9`

Blueprint warning categories:

- Enabled shotgun taxonomy route still needs a documented decision.
- Enabled shotgun taxonomy route has no selected database/reference row.
- Demo metadata has headers but no samples.
- Methods checklist still has six open gates.
- Five core methods checklist items are still missing.

Readiness audit summary:

- Status: `FAIL`
- Error: `no_project_rows`
- Message: `No metadata rows found for project: _blueprint_demo`
- Eligible route rows: `0` for taxprofiler, MAG, ampliseq, and funcscan.

## Reviewer Conclusion

This is the desired behavior. The workspace is not blocked by missing setup for
future agents; it is intentionally gated against pretending a template/demo is a
real analysis.

The next practical step is not to change the goal. The next practical step is to
choose one real project or named validation/reproduction upgrade, fill the
project blueprint with real metadata and database decisions, run readiness, then
use the existing route command stubs and assertion stubs.

If there is no selected real project or named upgrade, stop expanding setup and
refresh the existing audits instead.

# Bacterial WGS Workspace

This workspace is designed for practical bacterial genome analysis with reusable pipelines, shared databases, and future-agent documentation.

Start here:

```bash
bash 09_scripts/00_check_system.sh
python3 09_scripts/03_audit_wgs_workspace.py --json
sed -n '1,220p' docs/future_agent_quickstart.md
```

Default routes:

- `Bactopia v4.0.0` for broad isolate WGS workflows; official test technically passed.
- `nf-core/bacass 2.6.0` for assembly/annotation route validation; official test technically passed after resume.
- `nf-core/bactmap 1.0.0` for reference mapping and SNP outputs; one-sample compatibility test passed, with Bactopia Snippy now validated as the bounded cohort SNP/tree route.

Current validation evidence:

```bash
sed -n '1,220p' 08_reports/workspace_readiness/route_validation_status.md
```

Shared database root:

```text
/mnt/storage/db
```

The symlink `03_databases/shared_db` points to that shared root. Do not duplicate large databases into this workspace.

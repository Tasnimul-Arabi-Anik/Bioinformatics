# Metagenome Workspace

This workspace is for reproducible metagenomics analysis using nf-core/Nextflow routes and small reusable helpers.

Start here:

```bash
bash 09_scripts/00_check_system.sh
python3 09_scripts/40_audit_future_agent_readiness.py --json
python3 09_scripts/33_audit_comprehensive_workspace_readiness.py --json
sed -n '1,220p' docs/future_agent_quickstart.md
```

Primary routes:

- `nf-core/taxprofiler` for shotgun taxonomic profiling
- `nf-core/mag` for metagenome assembly and MAG recovery
- `nf-core/ampliseq` for amplicon analysis
- `nf-core/funcscan` for selected functional screening

Large shared databases belong under `/mnt/storage/db`.

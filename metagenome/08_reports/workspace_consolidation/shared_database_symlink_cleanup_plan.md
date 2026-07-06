# Shared Database Symlink Cleanup Plan

Status: `PASS`

Generated: `2026-07-06T11:29:49+00:00`

## Summary

- Planned candidates: `0`
- Ready for explicit approval: `0`
- Blocked/review needed: `0`
- Potential workspace copy size moved off SSD after execution: `0` GB
- Backup root used by generated commands: `/mnt/storage/db/_workspace_backups/metagenome`

## Safety Position

This helper did not move, delete, or symlink any database. It only generated an approval packet.
The generated execute script moves each workspace copy into a storage backup directory, then creates a symlink at the original workspace path.
This keeps command paths stable and preserves a rollback copy, but it still requires explicit user approval before execution.

## Approval-Gated Commands

After explicit approval, run:

```bash
METAGENOME_APPROVED_DB_SYMLINK_CLEANUP=yes bash /home/ai-pc/Work/Bioinformatics/metagenome/06_runs/_workspace_consolidation/database_cleanup/shared_database_symlink_cleanup_execute.sh
bash 09_scripts/35_refresh_workspace_state.sh
```

If rollback is explicitly approved and needed, set `METAGENOME_DB_BACKUP_ROOT` to the backup root printed by the execute script and run:

```bash
METAGENOME_APPROVED_DB_SYMLINK_ROLLBACK=yes METAGENOME_DB_BACKUP_ROOT=<backup_root> bash /home/ai-pc/Work/Bioinformatics/metagenome/06_runs/_workspace_consolidation/database_cleanup/shared_database_symlink_cleanup_rollback.sh
```

## Candidates

No candidate rows were selected.

## Issues

No issues found.

## Report Files

- JSON: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.json`
- Plan TSV: `/home/ai-pc/Work/Bioinformatics/metagenome/08_reports/workspace_consolidation/shared_database_symlink_cleanup_plan.tsv`
- Execute script: `/home/ai-pc/Work/Bioinformatics/metagenome/06_runs/_workspace_consolidation/database_cleanup/shared_database_symlink_cleanup_execute.sh`
- Rollback script: `/home/ai-pc/Work/Bioinformatics/metagenome/06_runs/_workspace_consolidation/database_cleanup/shared_database_symlink_cleanup_rollback.sh`

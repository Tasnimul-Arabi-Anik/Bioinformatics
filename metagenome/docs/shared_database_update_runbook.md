# Shared Database Update Runbook

Canonical database root:

```text
/mnt/storage/db
```

## Before Downloading

1. Check `01_metadata/_workspace_capabilities/database_tool_shortcuts.tsv`.
2. Run `python3 09_scripts/28_audit_shared_databases.py --json`.
3. Confirm the biological question and route need the database.
4. Record source URL, version/build, license or reuse terms, expected size, checksum or manifest evidence where available, and interpretation limitation.

## Installation Pattern

Use a versioned directory under `/mnt/storage/db/<database_family>/<version_or_build>/`.

Do not replace working database versions silently. Add a new versioned directory, validate it on a small route, then document whether the older version is retained or retired.

## Workspace References

The metagenome workspace should reference databases by absolute path, symlink, or pipeline database sheets. Do not duplicate large database trees into `03_databases/`.

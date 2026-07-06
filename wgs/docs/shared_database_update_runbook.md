# Shared Database Update Runbook

Canonical database root:

```text
/mnt/storage/db
```

## Before Downloading

1. Check `01_metadata/_workspace_capabilities/database_tool_registry.tsv`.
2. Check whether an equivalent database already exists under `/mnt/storage/db`.
3. Check existing local candidates listed in the registry.
4. Confirm the biological question and route need the database.
5. Record source URL, version/build, license or reuse terms, expected size, and limitation.

## Installation Pattern

Use a versioned directory:

```text
/mnt/storage/db/<database_family>/<version_or_build>/
```

Then update the registry with:

- canonical path
- version/build
- source URL
- checksum or manifest evidence
- expected and observed size
- biological question
- interpretation limitation
- update rule

## Workspace References

The WGS workspace should reference databases by absolute path or through `03_databases/shared_db`. Do not copy large database trees into `03_databases/`.

## Update Rule

Do not replace a working version silently. Add a new versioned directory, validate it on a small route, then mark the old one as retained or retired in the registry.

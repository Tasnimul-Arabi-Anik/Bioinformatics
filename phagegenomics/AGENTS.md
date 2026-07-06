# AGENTS.md - Phage Genomics Workspace Rules

## Mission

Use this workspace for phage-genomics analysis infrastructure while keeping the
main PhageFlow application in its own nested git repo.

## Rules

- Do not commit `tool-envs/`, `phageflow-env/`, logs, generated outputs, or
  downloaded databases.
- Keep canonical databases under `/mnt/storage/db`.
- Treat `PhageFlow/` as an independent repository unless the top-level control
  repo explicitly converts it to a submodule.
- Prefer small manifests, runbooks, and validation summaries over copying large
  tool or database trees.
- Run `git status --short` at the top-level Bioinformatics repo and inside
  `PhageFlow/` before changing files that cross repo boundaries.

#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

bash "$ROOT/09_scripts/00_check_system.sh" >/dev/null
python3 -m py_compile "$ROOT"/09_scripts/*.py
bash -n "$ROOT"/09_scripts/*.sh "$ROOT/smoke_test.sh"

for required in \
  "$ROOT/AGENTS.md" \
  "$ROOT/docs/future_agent_quickstart.md" \
  "$ROOT/docs/command_index.md" \
  "$ROOT/01_metadata/_workspace_capabilities/future_agent_task_shortcuts.tsv" \
  "$ROOT/templates/master_metadata.csv"; do
  test -s "$required"
done

echo "Metagenome smoke test passed"

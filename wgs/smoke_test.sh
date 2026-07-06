#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

bash "$ROOT/09_scripts/00_check_system.sh" >/dev/null
python3 -m py_compile "$ROOT"/09_scripts/*.py
bash -n "$ROOT"/09_scripts/*.sh "$ROOT/smoke_test.sh"
python3 "$ROOT/09_scripts/03_audit_wgs_workspace.py" --json >/dev/null

echo "WGS smoke test passed"

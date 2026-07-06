#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
export NXF_HOME="${NXF_HOME:-$ROOT/04_workflows/nextflow_home}"
if [ -x "$ROOT/04_workflows/java17_env/bin/java" ]; then
  export JAVA_HOME="$ROOT/04_workflows/java17_env"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
export NXF_VER="${NXF_VER:-26.04.4}"

mkdir -p "$ROOT/07_results/_validation/bactopia_test" "$ROOT/04_workflows/work/bactopia_test" "$ROOT/10_logs"

nextflow run bactopia/bactopia \
  -r v4.0.0 \
  -profile test,docker \
  -c "$ROOT/05_configs/nextflow_wgs_local.config" \
  -work-dir "$ROOT/04_workflows/work/bactopia_test" \
  -resume \
  --outdir "$ROOT/07_results/_validation/bactopia_test" \
  2>&1 | tee "$ROOT/10_logs/bactopia_test_$(date -u +%Y%m%d_%H%M%S).log"

#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
export NXF_HOME="${NXF_HOME:-$ROOT/04_workflows/nextflow_home}"
if [ -x "$ROOT/04_workflows/java17_env/bin/java" ]; then
  export JAVA_HOME="$ROOT/04_workflows/java17_env"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
export NXF_VER="${NXF_VER:-26.04.4}"

mkdir -p "$ROOT/07_results/_validation/bacass_test" "$ROOT/04_workflows/work/bacass_test" "$ROOT/10_logs"

nextflow run nf-core/bacass \
  -r 2.6.0 \
  -profile test,docker \
  -c "$ROOT/05_configs/nextflow_wgs_local.config" \
  -work-dir "$ROOT/04_workflows/work/bacass_test" \
  -resume \
  --outdir "$ROOT/07_results/_validation/bacass_test" \
  2>&1 | tee "$ROOT/10_logs/bacass_test_$(date -u +%Y%m%d_%H%M%S).log"

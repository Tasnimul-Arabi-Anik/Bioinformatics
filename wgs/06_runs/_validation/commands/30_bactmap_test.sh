#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
export NXF_HOME="${NXF_HOME:-$ROOT/04_workflows/nextflow_home}"
if [ -x "$ROOT/04_workflows/java17_env/bin/java" ]; then
  export JAVA_HOME="$ROOT/04_workflows/java17_env"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
export NXF_VER="${NXF_VER:-25.04.6}"

mkdir -p "$ROOT/07_results/_validation/bactmap_test" "$ROOT/04_workflows/work/bactmap_test" "$ROOT/10_logs"

# As of 2026-07-06, the pinned nf-core/bactmap 1.0.0 official test profile
# references a missing upstream FASTA URL. Keep this command as the exact
# official test attempt, and use 31_bactmap_compat_test.sh for the bounded
# local compatibility validation.
nextflow run nf-core/bactmap \
  -r 1.0.0 \
  -profile test,docker \
  -c "$ROOT/05_configs/nextflow_wgs_local.config" \
  -work-dir "$ROOT/04_workflows/work/bactmap_test" \
  -resume \
  --outdir "$ROOT/07_results/_validation/bactmap_test" \
  2>&1 | tee "$ROOT/10_logs/bactmap_test_$(date -u +%Y%m%d_%H%M%S).log"

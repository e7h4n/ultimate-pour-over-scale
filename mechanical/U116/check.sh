#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p build/Checks
if [ "$#" = 0 ]; then
  set -- build print_frame parts diff refit flex preview model printed access hardware motion ports extra path reseat probe finalcheck
fi
python Source/check.py "$@"

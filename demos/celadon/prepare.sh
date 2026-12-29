#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Only modify build-local copies of the two renderer files.
set -eu
out=${1:?pass an absolute build directory}
cd "$(dirname "$0")"
mkdir -p "$out"
cp ../../main/fx_common.c ../../main/fx_neon.c "$out/"
patch -d "$out" -p1 -F0 --batch --forward < main/celadon.patch

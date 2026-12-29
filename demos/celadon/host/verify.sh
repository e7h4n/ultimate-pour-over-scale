#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
set -eu
cd "$(dirname "$0")/.."
sh prepare.sh "$PWD/build-host"
cp ../../tools/sim/fx_sim.c build-host/
patch -d build-host -p1 -F0 --batch --forward < host/sim.patch
cc -std=c11 -O3 -Wall -Wextra -Werror -Imain -I../../main -I../../tools/sim \
    build-host/fx_sim.c build-host/fx_common.c build-host/fx_neon.c \
    ../../tools/sim/fx_demo.c ../../main/flow.c -lm -o build-host/sim
unset BLOOM SWITCH
build-host/sim check
BLOOM=1 build-host/sim check
python3 host/check.py

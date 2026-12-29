#!/bin/sh
# All tests use model hardware, no device, no network, no Flash.
set -eu
cd "$(dirname "$0")/../.."
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
export CF="-O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all"
export ASAN_OPTIONS=detect_leaks=0
cc $CF -Imain -o "$T/fx" tools/sim/fx_sim.c tools/sim/fx_demo.c main/fx_common.c main/flow.c main/fx_neon.c -lm
"$T/fx" flow
"$T/fx" check
cc $CF -Itools/sim/stubs -Imain -Imain/cw -Icommon tools/sim/check.c main/flow.c main/scale.c main/dose.c    main/cw/duo.c main/cw/pour.c common/wire.c -lm -o "$T/scale"
"$T/scale"
cc $CF -Itools/sim/stubs -Ic6/main -Icommon tools/sim/bridge_test.c -lm -o "$T/c6"
"$T/c6"
cc $CF -DCONFIG_FLOAT_TF_LOG=1 -DCONFIG_FLOAT_DRDY_SKEW_US=2000 -Itools/sim/stubs -Imain -Imain/cw -Icommon \
    tools/sim/record_test.c main/adc_pair.c main/inputs.c main/brew_log.c main/scale.c main/flow.c \
    main/cw/duo.c main/cw/pour.c -lm -o "$T/record"
(cd "$T" && ./record)
sh tools/sim/power.sh "$T"
sh tools/sim/board.sh "$T/board"
"$T/board"
"$T/board" fail
sh tools/sim/board.sh "$T/power-board" -DCONFIG_FLOAT_C6_POWER=1 -DCONFIG_FLOAT_OFF_OK=19 main/p4_power.c
"$T/power-board"
echo "ALL PC CHECKS PASSED"

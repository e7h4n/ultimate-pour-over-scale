#!/bin/sh
# All tests use model hardware, no device, no network, no Flash.
set -eu
cd "$(dirname "$0")/../.."
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
export CF="-O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all"
export ASAN_OPTIONS=detect_leaks=0
cc $CF -Imain -o "$T/fx" tools/sim/fx_sim.c main/fx_common.c main/flow.c main/fx_neon.c -lm
"$T/fx" flow
"$T/fx" check
cc $CF -Itools/sim/stubs -Imain -Imain/cw -Icommon tools/sim/check.c main/flow.c main/scale.c main/dose.c    main/cw/duo.c main/cw/pour.c common/wire.c -lm -o "$T/scale"
"$T/scale"
cc $CF -Itools/sim/stubs -Ic6/main -Icommon tools/sim/bridge_test.c -lm -o "$T/c6"
"$T/c6"
sh tools/sim/board.sh "$T/board"
"$T/board"
"$T/board" fail
echo "ALL PC CHECKS PASSED"

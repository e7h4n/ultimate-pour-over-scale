#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
output=$1
shift
cc -pthread -std=c11 -Wall -Wextra -Werror -DCONFIG_APP_BUILD_TYPE_RAM=0 -DESP_PLATFORM \
    -Itools/sim/stubs -Imain -Imain/cw -Icommon ${CF:--O2} tools/sim/board.c tools/sim/rtos.c \
    main/flow.c main/scale.c main/inputs.c main/dose.c main/dose_store.c main/cw/duo.c main/cw/pour.c \
    main/render.c main/fx_common.c main/fx_neon.c common/wire.c common/link.c "$@" -lm -o "$output"

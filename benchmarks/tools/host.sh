#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
pie=
if [ -f main/float_pie.S ]; then pie=-DFLOAT_PIE; fi
cc $pie -pthread -std=c11 -Wall -Wextra -Werror -DESP_PLATFORM -DFLOAT_HOST -DCONFIG_PM_ENABLE=1 \
  -DCONFIG_SPIRAM_SPEED="${1:-200}" -Itools/stubs -Imain -Imain/cw -Icommon \
  ${CF:--O2} tools/mock.c tools/rtos.c main/render.c main/flow.c main/scale.c main/inputs.c main/dose.c \
  main/cw/duo.c main/cw/pour.c main/fx_common.c main/fx_neon.c \
  common/wire.c common/link.c -lm -lz -o "$2"

#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
for mode in low high; do
    polarity=
    if [ "$mode" = high ]; then polarity=-DCONFIG_FLOAT_TP_ACTIVE_HIGH=1; fi
    cc ${CF:--O2} -DPOWER_TEST -DCONFIG_FLOAT_C6_POWER=1 -DCONFIG_FLOAT_P4_EN=18 \
        -DCONFIG_FLOAT_OFF_OK=19 -DCONFIG_FLOAT_TP_INT=3 $polarity \
        -DCONFIG_FLOAT_UART1=1 -DCONFIG_FLOAT_TX=16 -DCONFIG_FLOAT_RX=17 \
        -DCONFIG_FLOAT_TF_LOG=1 -DCONFIG_FLOAT_TF_CLK=10 -DCONFIG_FLOAT_TF_CMD=11 -DCONFIG_FLOAT_TF_D0=14 \
        -Itools/sim/stubs -Imain -Imain/cw -Icommon -Ic6/main tools/sim/power_test.c \
        c6/main/c6_power.c main/p4_power.c main/tf_card.c main/brew_log.c -o "$1/power"
    mkdir "$1/$mode" "$1/$mode-fail"
    (cd "$1/$mode" && ../power)
    (cd "$1/$mode-fail" && ../power fail)
done

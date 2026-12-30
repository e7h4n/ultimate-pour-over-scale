#!/bin/bash
set -o pipefail
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
sed -n '/^static bool f33_ready/,/^}/p' ../../../firmware/scale/main/p4_link_panel.c > "$tmp/gate_extract.h"
cc -Wall -Wextra -Werror -std=c11 -O2 -I"$tmp" test.c -lm -o "$tmp/verify"
"$tmp/verify" > ../Checks/firmware.txt
cat ../Checks/firmware.txt
root=../../..
cmp "$root/firmware/scale/main/a5_console.h" "$root/firmware/probe/main/a5_console.h"
cmp "$root/firmware/scale/main/f33_r3_pins.h" f33_pins.h
cc -Wall -Wextra -Werror -std=c11 -O2 -I"$root/firmware/probe/main" usb_test.c -o "$tmp/usb"
"$tmp/usb" | tee -a ../Checks/firmware.txt

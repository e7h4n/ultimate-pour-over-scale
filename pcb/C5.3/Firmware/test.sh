#!/bin/bash
set -o pipefail
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
sed -n '/^static bool f33_ready/,/^}/p' ../../../firmware/scale/main/p4_link_panel.c > "$tmp/gate_extract.h"
cc -Wall -Wextra -Werror -std=c11 -O2 -I"$tmp" test.c -lm -o "$tmp/verify"
"$tmp/verify"
root=../../..
cc -Wall -Wextra -Werror -std=c11 -O2 -I"$root/firmware/scale/main" usb_test.c -o "$tmp/usb"
"$tmp/usb"

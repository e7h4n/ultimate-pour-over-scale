#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
set -eu
cd "$(dirname "$0")/.."
mkdir -p build-host
cd build-host

compile_tool() {
    "${CC:-cc}" -std=c11 -I../main -Wall -Wextra -Werror -ffp-contract=off -O2 "../host/$1.c" -lz -lm -o "$1"
}

compile_tool prepare
compile_tool check
compile_tool clean-check
./prepare
./check > actual.txt
cmp ../host/checks.txt actual.txt
./clean-check
python3 -B ../host/check_feed.py
echo "12 cards, entry, exit, visible bounds, CRCs and transfer verified"

#!/bin/sh
set -eu
dir=$(realpath "$1")
lo=$(awk '$NF=="__fx_begin"{print $1}' "$dir/replay.syms")
hi=$(awk '$NF=="__fx_end"{print $1}' "$dir/replay.syms")
cc -fPIC -shared -O2 -I"$QEMU_INC" profile.c -o profile.so
qemu-riscv32 -plugin "$PWD/profile.so,lo=$lo,hi=$hi,ref=$dir/counts.csv" "$dir/replay" > "$2.pc"

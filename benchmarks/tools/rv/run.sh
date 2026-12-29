#!/bin/sh
# IDF v5.5.7 environment with a previously built RAM tree, QEMU 7.2 + its qemu-plugin.h
set -eu
cd "$(dirname "$0")/../.."
build="$(realpath "$1")"
out="$(realpath -m "$2")"
step=${3:-1}
case "$step" in 1|2) ;; *) exit 2;; esac
mkdir -p "$out"
o="$build/esp-idf/main/CMakeFiles/__idf_main.dir"
python tools/rv/map.py "$build/p4_link_r1.elf" "$out"
pie=
if [ -f main/float_pie.S ]; then
    python tools/rv/kernels.py "$build/p4_link_r1.elf" "$out"
    pie=-DFLOAT_RV_REFERENCE
fi
cc $pie -I"$out" -fPIC -shared -O2 -I"${QEMU_INC:?set QEMU_INC to the QEMU plugin include directory}" tools/rv/count.c -o "$out/count.so"
riscv32-esp-elf-gcc $pie @"$build/toolchain/cflags" -DSTEP="$step" -std=gnu17 -O2 -DESP_PLATFORM -Imain -Imain/cw -Icommon \
  -nostartfiles -Wl,--no-relax,--gc-sections,-T,"$out/map.ld",-Map,"$out/replay.map" tools/rv/render.c \
  "$out/map.S" "$o"/flow.c.obj "$o"/scale.c.obj "$o"/cw/duo.c.obj "$o"/cw/pour.c.obj \
  -Wl,--start-group -lm -lc -lgcc -lnosys -Wl,--end-group -o "$out/replay"
riscv32-esp-elf-nm -nS "$out/replay" > "$out/replay.syms"
lo=$(awk '$NF=="__fx_begin"{print $1}' "$out/replay.syms")
hi=$(awk '$NF=="__fx_end"{print $1}' "$out/replay.syms")
python tools/rv/map.py "$build/p4_link_r1.elf" "$out" verify
qemu-riscv32 -plugin "$out/count.so,lo=$lo,hi=$hi" "$out/replay" > "$out/counts.csv"
python tools/rv/summary.py "$out/counts.csv" "$step" > "$out/summary.csv"

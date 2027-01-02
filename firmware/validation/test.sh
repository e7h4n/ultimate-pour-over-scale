#!/bin/sh
set -eu
cd "$(dirname "$0")"
dst="${1:?output folder}"
mkdir -p "$dst"
dst=$(cd "$dst" && pwd)
python calibration_test.py "$dst" > "$dst/calibration-check.txt"
root=$(cd ../.. && pwd)
m=$root/firmware/scale/main
stub=$root/firmware/validation/stubs
common=$root/firmware/scale/common
flags="-std=gnu11 -Wall -Wextra -Werror -g -O1 -fsanitize=undefined,address -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie"
export ASAN_OPTIONS=detect_leaks=0
build_host(){
    cc -I"$m" -I"$m/cw" -I"$stub" -I"$common" "$m/scale.c" "$m/flow.c" "$m/cw/duo.c" "$m/cw/pour.c" "$common/sdio_slot.c" "$@" -lm
}
build_host $flags scale_test.c -o "$dst/scale_checks"
"$dst/scale_checks" > "$dst/scale_checks.txt"
tail -2 "$dst/scale_checks.txt"
build_host $flags record_test.c "$m/inputs.c" "$m/bridge.c" "$m/brew_log.c" "$m/brew_store.c" -DCONFIG_FLOAT_FLASH_LOG=1 -o "$dst/history"
histdir=$(mktemp -d "$dst/flash.XXXXXXXX")
echo "$histdir" >"$dst/flash-path.txt"
(cd "$histdir" && "$dst/history") > "$dst/history.txt"
python archive_usb.py "$histdir" > "$dst/export.txt"
cat "$dst/export.txt"

build_host $flags "$m/bridge.c" unit.c -o "$dst/unit"
"$dst/unit" > "$dst/unit.txt"
cat "$dst/unit.txt"
build_host -std=gnu11 -Wall -Wextra -Werror -fPIC -O2 -shared -I"$dst" "$m/bridge.c" replay.c -o "$dst/replay.so"
# GPIO/task shims are defined in gpio_test.c; shadow only the SDK includes.
mock=$(mktemp -d)
mkdir -p "$mock/driver" "$mock/freertos"
for h in driver/gpio esp_rom_sys esp_timer freertos/FreeRTOS freertos/queue freertos/task; do
    printf '/* Host stub. */\n' > "$mock/$h.h"
done
cc $flags -I"$mock" -I"$m" -I"$m/cw" -I"$common" gpio_test.c -lm -o "$dst/gpio_test"
"$dst/gpio_test" > "$dst/gpio_test.txt"
cat "$dst/gpio_test.txt"
python bench_test.py > "$dst/bench-tests.txt"
python bench.py wiring ../../pcb/C5.3/Assembly/unpowered.csv > "$dst/board-status.json"
python r3_tags.py "$dst" > "$dst/assets.txt"
build_host $flags "$m/tag.c" r3_test.c -o "$dst/r3_test"
"$dst/r3_test" "$dst/tags" > "$dst/r3.txt"
cat "$dst/r3.txt"
cc $flags -DCONFIG_FLOAT_C53=1 -I"$m" -I"$m/cw" -I"$common" -I../../pcb/C5.3/Firmware c53_test.c "$m/c53_power_sense.c" "$m/bridge.c" "$m/scale.c" "$m/flow.c" "$m/cw/duo.c" "$m/cw/pour.c" "$m/tag.c" -lm -o "$dst/c53_test"
"$dst/c53_test" > "$dst/c53.txt"
cat "$dst/c53.txt"
bash power_mock.sh "$dst"
bash reader_mock.sh "$dst"

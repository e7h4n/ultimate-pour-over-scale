#!/bin/sh
set -eu
cd "$(dirname "$0")"
dst="${1:?output folder}"
mkdir -p "$dst"
dst=$(cd "$dst" && pwd)
python calibration_test.py "$dst" > "$dst/calibration-check.txt"
root=$(cd ../.. && pwd)
m=$root/firmware/scale/main
stub=$root/tools/sim/stubs
common=$root/firmware/scale/common
flags="-std=gnu11 -Wall -Wextra -Werror -g -O1 -fsanitize=undefined,address -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie"
export ASAN_OPTIONS=detect_leaks=0
build_host(){
    cc -I"$m" -I"$m/cw" -I"$stub" -I"$common" "$m/scale.c" "$m/flow.c" "$m/cw/duo.c" "$m/cw/pour.c" "$common/wire.c" "$@" -lm
}
build_host $flags "$root/tools/sim/check.c" "$m/dose.c" -o "$dst/old_checks"
"$dst/old_checks" > "$dst/old_checks.txt"
tail -2 "$dst/old_checks.txt"
build_host $flags "$root/tools/sim/record_test.c" "$m/adc_pair.c" "$m/inputs.c" "$m/brew_log.c" -DCONFIG_FLOAT_TF_LOG=1 -DCONFIG_FLOAT_DRDY_SKEW_US=2000 -o "$dst/history"
histdir=$(mktemp -d)
(cd "$histdir" && "$dst/history") > "$dst/history.txt"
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
python bench.py wiring ../../pcb/A5-R3/Assembly/unpowered.csv > "$dst/board-status.json"
python r3_tags.py "$dst" > "$dst/assets.txt"
build_host $flags "$m/tag.c" r3_test.c -o "$dst/r3_test"
"$dst/r3_test" "$dst/tags" > "$dst/r3.txt"
cat "$dst/r3.txt"
bash power_mock.sh "$dst"
bash reader_mock.sh "$dst"

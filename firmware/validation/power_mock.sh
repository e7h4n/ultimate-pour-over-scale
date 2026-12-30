set -eu
cd "$(dirname "$0")"
dst=${1:?destination}
mock=$(mktemp -d)
mkdir -p "$mock/driver" "$mock/nimble" "$mock/soc" "$mock/freertos"
for h in sdkconfig driver/gpio soc/uart_pins nimble/nimble_port esp_log esp_sleep esp_err esp_lcd_types esp_timer freertos/FreeRTOS freertos/task;do
    printf '/* Host peripheral stub. */\n' > "$mock/$h.h"
done
for chip in P4 C6;do
    cc -std=gnu11 -Wall -Wextra -Werror -O1 -fsanitize=undefined,address -no-pie -I"$mock" -I../scale/main -I../scale/main/cw -I../scale/common -DTEST_$chip r3_power.c -o "$dst/mock_$chip"
    "$dst/mock_$chip" > "$dst/power_$chip.txt"
    cat "$dst/power_$chip.txt"
done

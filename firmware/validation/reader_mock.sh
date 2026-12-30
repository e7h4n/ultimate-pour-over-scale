set -eu
cd "$(dirname "$0")"
dst=${1:?destination}
mock=$(mktemp -d)
mkdir -p "$mock/driver" "$mock/freertos"
for h in driver/gpio driver/i2c_master esp_heap_caps esp_log esp_timer freertos/FreeRTOS freertos/task miniz;do
    echo '/* Host peripheral stub. */' > "$mock/$h.h"
done
(cd "$dst" && ld -r -b binary float_flavor.bin -o assets.o)
cc -std=gnu11 -Wall -Wextra -Werror -O1 -fsanitize=undefined,address -no-pie -Wl,-z,noexecstack -I"$mock" -I"$dst" -I../scale/main r3_reader.c ../scale/main/tag.c "$dst/assets.o" -lz -o "$dst/reader"
"$dst/reader" "$dst/tags" > "$dst/reader.txt"
cat "$dst/reader.txt"

set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
sed -n '/^+static bool f33_ready/,/^+}/s/^+//p' panel.patch > "$tmp/gate_extract.h"
cc -Wall -Wextra -Werror -std=c11 -O2 -I"$tmp" test.c -lm -o "$tmp/verify"
"$tmp/verify" > ../Checks/firmware.txt
cat ../Checks/firmware.txt

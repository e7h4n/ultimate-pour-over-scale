#!/bin/sh
# Compare all rendered pixels of both modes with the stock CPU split.
set -eu
cd "$(dirname "$0")/.."
dir="$(mktemp -d)"
mkdir -p "$dir/variant"
cp -R tools main common CMakeLists.txt sdkconfig.* "$dir/variant/"
(cd "$dir/variant" && patch -p1 < tools/tiles.patch)
for kind in base variant; do
  if [ "$kind" = base ]; then src=.; else src="$dir/variant"; fi
  sh "$src/tools/host.sh" 200 "$dir/$kind-test"
  "$dir/$kind-test" pixels > "$dir/$kind.log"
  grep '^PICTURE ' "$dir/$kind.log" > "$dir/$kind.crc"
  test "$(wc -l < "$dir/$kind.crc")" -eq "${EXPECTED_FRAMES:-6335}"
  grep -q 'FLOAT COMPLETE' "$dir/$kind.log"
done
cmp "$dir/base.crc" "$dir/variant.crc"
echo "All ${EXPECTED_FRAMES:-6335} host frame CRC32 values match, including both frame buffers over time."
echo "Digest of each list of per-frame CRC32 values"
for file in base variant; do printf '%s ' "$file"; sha256sum < "$dir/$file.crc"; done

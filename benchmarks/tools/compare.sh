#!/bin/sh
# Compare the tiled or vector renderer with the unmodified CPU split.
set -eu
if [ "$#" -gt 0 ]; then base=$(realpath "$1"); fi
cd "$(dirname "$0")/.."
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
if [ -f main/float_pie.S ]; then
    : "${base:?path to float-freq}"
    variant=.
else
    base=.
    variant="$dir/tiles"
    mkdir "$variant"
    cp -R tools main common "$variant/"
    patch -d "$variant" -p1 -F0 < tools/tiles.patch
fi
capture() {
    sh "$1/tools/host.sh" 200 "$dir/$2"
    "$dir/$2" pixels > "$dir/$2.log"
    grep -q 'FLOAT COMPLETE' "$dir/$2.log"
    grep '^PICTURE ' "$dir/$2.log" > "$dir/$2.crc"
    test "$(wc -l < "$dir/$2.crc")" -eq "${EXPECTED_FRAMES:-6335}"
}
capture "$base" base
capture "$variant" variant
if [ -f main/float_pie.S ]; then grep -q 'FLOAT PIE_OK' "$dir/variant.log"; fi
cmp "$dir/base.crc" "$dir/variant.crc"
echo "All ${EXPECTED_FRAMES:-6335} host frame CRC32 values match"
sha256sum "$dir/"*.crc

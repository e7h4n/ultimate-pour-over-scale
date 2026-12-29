#!/bin/sh
# Usage: sh tools/compare_pie.sh ../float-freq
set -eu
base=$(realpath "${1:?path to unmodified float-freq benchmark}")
cd "$(dirname "$0")/.."
dir=$(mktemp -d)
for kind in baseline vector; do
    if test "$kind" = baseline; then src="$base"; else src=.; fi
    sh "$src/tools/host.sh" 200 "$dir/$kind"
    "$dir/$kind" pixels > "$dir/$kind.log"
    grep -q 'FLOAT COMPLETE' "$dir/$kind.log"
    grep '^PICTURE ' "$dir/$kind.log" > "$dir/$kind.crc"
    test "$(wc -l < "$dir/$kind.crc")" -eq 6335
done
grep -q 'FLOAT PIE_OK' "$dir/vector.log"
cmp "$dir/baseline.crc" "$dir/vector.crc"
echo "6335 host reference frame CRCs agree"
sha256sum "$dir/"*.crc

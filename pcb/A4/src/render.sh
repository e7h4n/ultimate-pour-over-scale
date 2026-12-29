#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
kc=${KC:-kicad-cli}
for board in Main Rear;do
 "$kc" sch export pdf -o "View/$board.pdf" "$board/$board.kicad_sch"
done
tmpdir=$(mktemp -d)
g++ -std=c++17 -O3 -shared -fPIC src/view.cpp -o "$tmpdir/view.so"
python src/cadview.py "$tmpdir/view.so"
python src/drawing.py

#!/usr/bin/env bash
# Called from a newly created work directory when the archived fields are absent.
set -euo pipefail
SRC="$1"
rev=11d7071553000774a2d6bcbc26df1caadf620773
mkdir -p baseline/raw baseline/board
for ext in kicad_pcb kicad_pro; do
    git -C "$SRC" show "$rev:pcb/A5/Main/Main.$ext" >"baseline/board/Main.$ext"
done
echo "99c3df6975da767030783ffb518337151decccc0b38ecb3fb93a4a6fde0ac9e5  baseline/board/Main.kicad_pcb" | sha256sum -c -
"$KPY" scripts/geometry.py baseline/board/Main.kicad_pcb raw/Base.json
cd baseline
"$KPI" ../scripts/dc.py board/Main.kicad_pcb HP
"$KPY" -m kicad_irdrop board/Main.kicad_pcb --grid 0.0125 --rail '/HP:L2:1:U1:R8' --json raw/stock-HP-0.0125.json >raw/stock-HP-0.0125.log
for r in hp usb;do ARG="$r" "$KPI" ../scripts/dc.py board/Main.kicad_pcb gnd;done

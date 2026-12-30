#!/usr/bin/env bash
# Use a working copy. KPY needs KiCad pcbnew, KiPI and kicad-irdrop.
set -euo pipefail
cd "$(dirname "$0")"
D=$(cd .. && pwd)
KPY=${KPY:-python3}
PY=${PY:-python3}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p data logs maps raw
for board in Main Rear;do
  "$KPY" scripts/geometry.py "$D/$board/$board.kicad_pcb" "raw/$board.json"
done
# Base.json is the retained R2 polygon snapshot. Regenerate when available.
if test -f "$D/../A5/Main/Main.kicad_pcb";then
  "$KPY" scripts/geometry.py "$D/../A5/Main/Main.kicad_pcb" raw/Base.json
fi
for f in routes gaps bridge si;do "$PY" "scripts/$f.py" > "logs/$f.log" 2>&1;done
for case in r3 HP main;do "$KPY" -u scripts/dc.py "$D/Main/Main.kicad_pcb" "$case" > "logs/$case.log" 2>&1;done
for case in reader radio usbquiet hp usb bat v33;do
 ARG=$case "$KPY" -u scripts/dc.py "$D/Main/Main.kicad_pcb" gnd >"logs/$case-ground.log" 2>&1
done
KPY="$KPY" bash scripts/stock.sh "$D"
for st in before after; do
 for grid in lo nom hi wide air; do "$PY" scripts/coupling.py "$st-$grid";done
done
"$PY" scripts/edge.py >logs/edge.log
ngspice -b scripts/standby.cir >logs/standby.log
"$PY" scripts/audit.py

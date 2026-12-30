#!/usr/bin/env bash
# Use a working copy. KPY needs KiCad pcbnew, KiPI and kicad-irdrop.
set -euo pipefail
cd "$(dirname "$0")"
D=$(cd .. && pwd)
KPY=${KPY:-python3}
PY=${PY:-python3}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p data/dc logs raw
for board in Main Rear;do
  "$KPY" scripts/geometry.py "$D/$board/$board.kicad_pcb" "raw/$board.json"
done
for f in routes gaps bridge si;do "$PY" "scripts/$f.py" > "logs/$f.log" 2>&1;done
for case in r3 HP main local;do "$KPY" -u scripts/dc.py "$D/Main/Main.kicad_pcb" "$case" > "logs/$case.log" 2>&1;done
"$KPY" -u scripts/dc.py "$D/Rear/Rear.kicad_pcb" rear >logs/rear.log 2>&1
for case in reader radio usbquiet hp usb bat v33;do
 "$KPY" -u scripts/dc.py "$D/Main/Main.kicad_pcb" gnd "$case" >"logs/$case-ground.log" 2>&1
done
"$PY" scripts/adc_spacing.py >logs/adc_spacing.log
for side in A B; do
  "$KPY" -u scripts/dc.py "$D/Main/Main.kicad_pcb" bridge "$side" >"logs/bridge-$side.log" 2>&1
done
KPY="$KPY" bash scripts/stock.sh "$D"
for grid in lo nom hi wide air; do "$PY" scripts/coupling.py "$grid";done
"$PY" scripts/edge.py >logs/edge.log
ngspice -b scripts/standby.cir >logs/standby.log
"$PY" -c 'from pathlib import Path; p=Path("data/bias.txt"); p.write_text("".join(x.rstrip()+"\n" for x in p.read_text().splitlines()))'
if grep -iE 'error opening|error:|failed to|no such file' raw/{spice,sdio,edges}/*.log logs/standby.log; then
  exit 1
fi
"$PY" scripts/audit.py

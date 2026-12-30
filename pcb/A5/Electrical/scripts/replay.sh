#!/usr/bin/env bash
# Re-run in a clean folder. No edits to original artifacts or KiCad projects.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$(cd "${1:?supply the project root}" && pwd)"
DST="${2:?choose a new empty output folder name}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
KPY="${KPY:-python}"; KPI="${KPI:-python}"; KC="${KC:-kicad-cli}"; PY="${PY:-python}"
(cd "$SRC" && sha256sum -c "$KIT/INPUTS.sha256")
mkdir "$DST"
cd "$DST"
mkdir raw data maps
cp -R "$KIT/scripts" .
if [[ -f "$KIT/REFERENCE.sha256" ]];then
    (cd "$KIT" && sha256sum -c REFERENCE.sha256)
    cp -R "$KIT/baseline" .
    cp "$KIT/raw/Base.json" raw/
else
    KPY="$KPY" KPI="$KPI" bash scripts/reference.sh "$SRC"
fi
D="$SRC/pcb/A5"
for b in Main Rear; do
    "$KC" sch erc --format json --exit-code-violations -o "raw/$b-ERC.json" "$D/$b/$b.kicad_sch"
    "$KC" pcb drc --all-track-errors --schematic-parity --format json --exit-code-violations -o "raw/$b-DRC.json" "$D/$b/$b.kicad_pcb"
    "$KPY" scripts/geometry.py "$D/$b/$b.kicad_pcb" "raw/$b.json"
done
KPY="$KPY" bash scripts/stock.sh "$D"
unset ARG
base="$D/Main/Main.kicad_pcb"
for mode in HP main socket; do "$KPI" scripts/dc.py "$base" "$mode"; done
for r in hp usb bat v33; do ARG="$r" "$KPI" scripts/dc.py "$base" gnd; done
for r in A B; do ARG="$r" "$KPI" scripts/dc.py "$base" bridge; done
"$KPI" scripts/dc.py "$D/Rear/Rear.kicad_pcb" rear
"$PY" scripts/bridge.py | tee data/ngspice-validation.txt
for mode in budget gaps routes si atlc_batch cross_section; do "$PY" "scripts/$mode.py"; done
for stage in before after; do
    for grid in lo nom hi wide air; do "$PY" scripts/coupling.py "$stage-$grid"; done
done
"$PY" scripts/edge.py
"$PY" scripts/plots.py
"$PY" scripts/check.py | tee data/checks.txt

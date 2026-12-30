#!/bin/bash
set -eu
# Unmodified kicad-irdrop CLI, net names include KiCad root slash.
D=${1:?A5 board root}
KPY=${KPY:-python}
for grid in 0.05 0.025 0.02 0.0125;do
    "$KPY" -m kicad_irdrop "$D/Main/Main.kicad_pcb" --grid "$grid" --rail '/HP:L2:1:U1:R8' --json "raw/stock-HP-$grid.json" >"raw/stock-HP-$grid.log"
done
for grid in 0.05 0.025; do
    "$KPY" -m kicad_irdrop "$D/Main/Main.kicad_pcb" --grid "$grid" --rail '/VBUS:J2:0.5:U8' --rail '/BAT:J3:1:F2' --rail '/CELL:F2:1:U8' --json "raw/stock-Main-$grid.json" >"raw/stock-Main-$grid.log"
    "$KPY" -m kicad_irdrop "$D/Rear/Rear.kicad_pcb" --grid "$grid" --rail '/BUS:J1:0.5:F1' --rail '/VBUS:F1:0.5:J2' --json "raw/stock-Rear-$grid.json" >"raw/stock-Rear-$grid.log"
done

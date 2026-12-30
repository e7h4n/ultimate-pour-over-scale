#!/usr/bin/env bash
# Run only in a disposable project copy. This replaces the PCB, schematic,
# tables, checks and local libraries from the A5 source and reviewed routes.
set -euo pipefail
cd "$(dirname "$0")/.."
KC="${KC:-kicad-cli}"
KPYTHON="${KPYTHON:-python3}"
mkdir -p Checks View/Layers
python3 src/routeio.py
"$KPYTHON" src/fill.py Main/Main.kicad_pcb Rear/Rear.kicad_pcb
for b in Main Rear; do
    "$KC" sch export netlist --format kicadxml -o "Checks/$b.xml" "$b/$b.kicad_sch"
    "$KC" sch erc --format json --exit-code-violations -o "Checks/$b-ERC.json" "$b/$b.kicad_sch"
    "$KC" pcb drc --all-track-errors --schematic-parity --format json --exit-code-violations -o "Checks/$b-DRC.json" "$b/$b.kicad_pcb"
    "$KC" sch export pdf --exclude-pdf-property-popups -o "View/$b.pdf" "$b/$b.kicad_sch"
    "$KC" pcb export svg --mode-multi --layers F.Cu,In1.Cu,In2.Cu,B.Cu --common-layers Edge.Cuts --black-and-white --drill-shape-opt 2 --page-size-mode 2 --exclude-drawing-sheet -o View/Layers "$b/$b.kicad_pcb"
done
python3 src/ports.py
python3 src/mask.py | tee Checks/DFM.txt
"$KPYTHON" src/verify_pcb.py
"${PLOT_PYTHON:-python3}" src/check_plots.py | tee -a Checks/DFM.txt
bash Firmware/test.sh

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
kc=${KC:-kicad-cli}
board_python() { PYTHONPATH="${KEYS:-${PYTHONPATH:-}}" "${KPYTHON:-/usr/bin/python3}" "$@"; }
for board in Main Rear; do
 "$kc" sch export netlist --format kicadxml -o Checks/"$board".xml "$board/$board.kicad_sch"
 "$kc" sch erc --exit-code-violations -o Checks/"$board".erc "$board/$board.kicad_sch"
 "$kc" pcb drc --all-track-errors --exit-code-violations --schematic-parity -o Checks/"$board".drc "$board/$board.kicad_pcb"
done
# Keep machine-specific KiCad library and project paths out of the netlists.
python - <<'PYTHON'
from pathlib import Path
for board in ('Main','Rear'):
    xml = Path('Checks', board + '.xml')
    xml.write_text(xml.read_text().replace(str(Path.cwd()) + '/', ''))
PYTHON
board_python src/verify_pcb.py
board_python src/audit.py
python src/paths.py
python src/straps.py
python src/mappings.py
python Sim/direct.py
bash Firmware/test.sh

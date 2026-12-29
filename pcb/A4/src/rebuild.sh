#!/usr/bin/env bash
# Run only inside a working copy. The unchanged, supplied A3 rear board is an input.
set -euo pipefail
cd "$(dirname "$0")/.."
tmpdir=$(mktemp -d)
g++ -std=c++17 -O3 src/route.cpp -o "$tmpdir/route"
python src/design.py
python src/routes.py "$tmpdir/route" Main
PYTHONPATH="${KEYS:-${PYTHONPATH:-}}" "${KPYTHON:-/usr/bin/python3}" src/fill.py Main/Main.kicad_pcb
bash src/recheck.sh

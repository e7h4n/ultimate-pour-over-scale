#!/usr/bin/env bash
# Published PNGs are orthogonal KiCad renders. Run after the local STEP bodies exist.
set -euo pipefail
cd "$(dirname "$0")/.."
for item in 'Main bottom 2088 1024 1.90 B' 'Rear top 1336 1056 1.20 F' 'Rear bottom 1224 1000 1.20 B' 'Main top 2008 944 1.86 F';do
  set -- $item
  "${KC:-kicad-cli}" pcb render --side "$2" --background transparent --quality high --width "$3" --height "$4" --zoom "$5" -o "${OUT:-View}/$1-$6.png" "$1/$1.kicad_pcb"
done

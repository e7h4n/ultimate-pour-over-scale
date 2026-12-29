#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
for fw in "$@"; do
 (cd "$fw"; sha256sum --check "$here/Firmware/panel.sha256"; git apply --check "$here/Firmware/panel.patch")
 echo "Matched $(basename "$fw")"
done

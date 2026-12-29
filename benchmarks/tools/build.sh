#!/bin/sh
# Requires the ESP-IDF v5.5.7 environment. Build only, no serial access.
set -eu
cd "$(dirname "$0")/.."
variant=${1:?choose primary, half or ps80}
dir=$(realpath -m "${2:?provide an empty build folder}")
defaults=sdkconfig.defaults
half=OFF
case "$variant" in
    primary) ;;
    half) half=ON ;;
    ps80) defaults=sdkconfig.ps80 ;;
    *) exit 1 ;;
esac
if test -e "$dir/sdkconfig"; then echo "Choose an empty build directory." >&2; exit 1; fi
idf.py -B "$dir" -D SDKCONFIG="$dir/sdkconfig" -D "SDKCONFIG_DEFAULTS=$defaults;sdkconfig.ram" \
       -D P4_LINK_FX=1 -D FLOAT_HALF_RATE="$half" build

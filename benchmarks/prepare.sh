#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Build isolated RAM projects from the same firmware and host stubs.
set -eu
out=$(realpath -m "${1:?pass a new output directory}")
cd "$(dirname "$0")"
mkdir "$out"
for name in float-freq float-pie; do
    dir="$out/$name"
    mkdir -p "$dir/ram" "$dir/checks" "$dir/tools/rv"
    cp -R ../main ../common ../CMakeLists.txt ../sdkconfig.defaults "$dir/"
    cat ../sdkconfig.ram sdkconfig.bench > "$dir/sdkconfig.ram"
    sed 's/^CONFIG_SPIRAM_SPEED_200M=y$/CONFIG_SPIRAM_SPEED_80M=y/' ../sdkconfig.defaults > "$dir/sdkconfig.ps80"
    cp main/* "$dir/main/"
    cp -R ../tools/sim/stubs ../tools/sim/rtos.c tools/mock.c tools/build.sh tools/host.sh tools/check.sh \
        tools/power*.py tools/verify_images.py "$dir/tools/"
    cp -R tools/stubs/. "$dir/tools/stubs/"
    cp tools/rv/COPYING tools/rv/count.c tools/rv/map.py tools/rv/render.c tools/rv/run.sh tools/rv/summary.py "$dir/tools/rv/"
    patch -d "$dir" -p1 -F0 < reset.patch
    if [ "$name" = float-pie ]; then
        cp pie/float_pie.S pie/float_pie.h "$dir/main/"
        cp -R tools/profile tools/summarize.py "$dir/tools/"
        cp tools/compare.sh "$dir/tools/compare_pie.sh"
        cp tools/rv/kernels.py tools/rv/lanes.py "$dir/tools/rv/"
        patch -d "$dir" -p1 -F0 < tools/tiles.patch
        patch -d "$dir" -p1 -F0 < pie/vector.patch
    else
        cp tools/build-tiles.sh tools/tiles.patch tools/compare.sh "$dir/tools/"
    fi
done

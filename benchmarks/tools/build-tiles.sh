#!/bin/sh
# Isolated copy. The main source directory keeps its original split.
set -eu
cd "$(dirname "$0")/.."
out="$(realpath -m "${1:?supply an empty scratch directory}")"
mode=${2:-primary}
case "$mode" in primary|half) ;; *) exit 1;; esac
mkdir -p "$out"
mkdir "$out/src"
cp -R main common tools CMakeLists.txt sdkconfig.* "$out/src/"
(cd "$out/src" && patch -p1 -F0 < tools/tiles.patch && sh tools/build.sh "$mode" "$out/build")

#!/bin/sh
# Linux, POSIX threads and zlib. No hardware or real time measurements.
set -eu
cd "$(dirname "$0")/.."
dir="$(mktemp -d)"
trap 'rm -rf "$dir"' EXIT
echo 'Host functional tests with synthetic clocks. No measured FPS, time or power.'
sh tools/host.sh 200 "$dir/primary"
sh tools/host.sh 80 "$dir/ps80"
CF="-O2 -DFLOAT_HALF_RATE" sh tools/host.sh 200 "$dir/half"
check() {
  "$dir/$1" "$2" > "$dir/$1-$2.log"
  if ! grep -q "$3" "$dir/$1-$2.log"; then cat "$dir/$1-$2.log"; exit 1; fi
  if [ "$2" = match ]; then
    test "$(grep -c 'status=PASS' "$dir/$1-$2.log")" -eq 2
    test "$(grep -c 'pairs=1050 late=0 .*events=1 tare=1 tds=1' "$dir/$1-$2.log")" -eq 2
    test "$(grep -c 'FLOAT REST_END' "$dir/$1-$2.log")" -eq 2
  fi
  if [ "$2" = miss ]; then
    grep -q 'name=brew .*missed=1 ' "$dir/$1-$2.log"
    grep -q 'cpu=200 .*status=PASS' "$dir/$1-$2.log"
  fi
  echo "OK  $1 / $2  ($3)"
}
check primary match 'FLOAT COMPLETE'
check ps80 match 'FLOAT COMPLETE'
check half match 'FLOAT COMPLETE'
check primary miss 'cpu=400 .*status=SLOW'
check half miss 'cpu=400 .*status=SLOW'
check primary contact 'contact=1'
grep -q 'cpu=400 .*status=INVALID' "$dir/primary-contact.log"
check primary dsi 'cpu=400 .*status=INVALID'
check primary te 'cpu=400 .*status=INVALID'
check primary stall 'late=1'
grep -q 'cpu=400 .*status=INVALID' "$dir/primary-stall.log"
check primary stop 'FLOAT ABORT'
check primary clock 'FLOAT CLOCK_FAIL'
check primary memory 'FLOAT CLOCK_FAIL'
echo 'Histogram boundaries, renderer CRC per paired frame, both frequency windows per profile, fault and stop behavior checked.'

#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/.."
unset BLOOM SWITCH
sh host/verify.sh
cd build-host
# Reproduce the README frame during the second pour.
./sim 0 26 5 30 | ffmpeg -v error -y -f rawvideo -s 960x192 -pix_fmt rgb24 -framerate 30 -i - \
    -vf 'select=eq(n\,149)' -threads 1 -frames:v 1 celadon.png

# Show the same eight seconds of the pour with and without bloom.
input=(-f rawvideo -s 960x192 -pix_fmt rgb24 -framerate 60)
ffmpeg -v error -y "${input[@]}" -i <(./sim 0 26 10 60) \
    "${input[@]}" -i <(BLOOM=1 ./sim 0 26 10 60) \
    -filter_complex '[0:v]pad=960:210:0:0:color=black,drawbox=x=0:y=200:w=960:h=1:color=0x303033:t=fill[a];[a][1:v]vstack=inputs=2,trim=start_frame=120,setpts=PTS-STARTPTS,scale=1920:804:flags=lanczos:out_color_matrix=bt709,format=yuv420p' \
    -c:v libx264 -preset veryfast -crf 13 -threads 4 -colorspace bt709 -color_trc bt709 \
    -color_primaries bt709 -movflags +faststart -an celadon-ab.mp4

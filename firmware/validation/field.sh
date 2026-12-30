#!/bin/sh
set -eu
dst=$1
c++ -Wall -Wextra -Werror -std=c++17 -O3 coupling.cpp -o "$dst/field"
echo "mesh_um,top_er,offset_um,source,node,C_fF,iterations" > "$dst/coupling.csv"
for params in '50 1 0' '30 1 0' '30 3.5 0' '30 3.5 800' '25 1 0';do
  "$dst/field" "$dst/rectangles.txt" $params >> "$dst/coupling.csv"
done

#!/bin/sh
# render.sh <outdir> : build, export netlist + svg -> png, verify
set -e
D=$(dirname "$0"); OUT=${1:-/tmp/cb}
rm -rf $OUT; python3 $D/build.py $OUT || echo "BUILD REPORTED PROBLEMS"
kicad-cli sch export netlist -o $OUT/out.net $OUT/comm-bridge.kicad_sch >/dev/null 2>&1
python3 $D/verify.py $OUT/out.net | tail -15
rm -rf $OUT/svg; mkdir -p $OUT/svg; kicad-cli sch export svg -o $OUT/svg $OUT/comm-bridge.kicad_sch >/dev/null 2>&1
for f in $OUT/svg/*-*.svg; do rsvg-convert -b white -w 3400 "$f" -o "${f%.svg}.png"; done
ls $OUT/svg/*.png

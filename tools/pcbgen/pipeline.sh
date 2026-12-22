#!/bin/sh
# Full board build: place, escape, autoroute, finish, close.
# Usage: sh tools/pcbgen/pipeline.sh <netlist> <work dir> <freerouting.jar> [passes]
# Leaves <work>/silk.kicad_pcb (+ final.kicad_pro, .kicad_dru, fp-lib-table, lib/); copy those to hardware/.
# The board in hardware/ also carries hand edits made after the last full run (see README), so a
# rebuild is a starting point, not a drop-in replacement.
set -e
T=$(dirname "$0"); NET=$1; W=$2; JAR=$3; P=${4:-30}
mkdir -p "$W"
pro() { cp "$W/placed.kicad_pro" "$W/$1.kicad_pro"; }
python3 "$T/build.py" "$NET" "$W/placed.kicad_pcb"
pro routed; python3 "$T/route.py" "$W/placed.kicad_pcb" "$W/routed.kicad_pcb" "$JAR" "$P"
pro patched; python3 "$T/patch_planes.py" "$W/routed.kicad_pcb" "$W/patched.kicad_pcb" J402.4 U402.28
python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import finish_loop as f; print('unconnected:', f.drc(sys.argv[2], sys.argv[3]))" "$T" "$W/patched.kicad_pcb" "$W/patched.rpt"
pro finished; python3 "$T/finish.py" "$W/patched.kicad_pcb" "$W/patched.rpt" "$W/finished.kicad_pcb"
python3 "$T/patch_planes.py" "$W/finished.kicad_pcb" "$W/finished.kicad_pcb"
pro hand; python3 "$T/handfix.py" "$W/finished.kicad_pcb" "$W/hand.kicad_pcb"
python3 "$T/close.py" "$W/hand.kicad_pcb" "$W/final.kicad_pcb" 4
pro silk; python3 "$T/silk.py" "$W/final.kicad_pcb" "$W/silk.kicad_pcb"
for i in 1 2 3; do python3 "$T/silk.py" --clean "$W/silk.kicad_pcb"; done
python3 "$T/dangling.py" "$W/silk.kicad_pcb"
python3 "$T/projlib.py" "$W/silk.kicad_pcb" "$W"
cp "$W/placed.kicad_dru" "$W/final.kicad_dru" 2>/dev/null || true

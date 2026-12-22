# pcbgen: board generator for comm-bridge rev A

Builds `hardware/comm-bridge.kicad_pcb` from the schematic netlist, and
the impedance test coupon `hardware/coupon/coupon.kicad_pcb`.

    kicad-cli sch export netlist --format kicadsexpr -o /tmp/cb.net hardware/comm-bridge.kicad_sch
    sh tools/pcbgen/pipeline.sh /tmp/cb.net /tmp/run freerouting-1.9.0.jar 30
    (copy /tmp/run/final.kicad_pcb, .kicad_pro, .kicad_dru to hardware/comm-bridge.*)
    python3 tools/pcbgen/coupon.py hardware/coupon/coupon.kicad_pcb

pipeline.sh runs, in order: build.py (place, planes, RF lines, fanout,
escape), route.py (Freerouting), patch_planes.py, finish.py,
patch_planes.py again, handfix.py (plan.HAND_ROUTES), and close.py.

Run it with the Python that ships with KiCad (it needs the `pcbnew`
module; it was written against KiCad 7). The footprint directory
defaults to `/usr/share/kicad/footprints`. On macOS pass
`/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints`.

- `plan.py` holds the outline, fixed part positions, RF chains, RF
  lines, net classes, zones and keep-outs. Coordinates are millimetres
  from the bottom-left corner of the board, y up, top view.
- `build.py` loads every footprint, assigns nets, places the fixed parts
  and RF chains, auto-places the rest next to the pads they connect to,
  then adds planes, scripted 50 ohm lines, thermal vias, ground
  stitching and via fences, the custom rules file and plane fanout vias.
- `route.py` runs Freerouting on everything else (Specctra DSN/SES).
  `ses.py` reads the session back in, because KiCad 7's own SES import
  only works inside the editor. The scripted RF tracks and fanout are
  kept as they are.
- `coupon.py` builds the coupon as a separate board: three pieces joined
  by mouse-bite tabs (100 mm line on the top piece, five 50 mm lines on
  the two bottom pieces), same stackup. Each piece has its own ground net
  because it is its own board once broken off.
- `escape.py` (run by build.py) fans the signal pins of the fine-pitch
  ICs (U201, U301, U402) out to 0.45/0.2 mm vias in staggered rows, and
  joins adjacent same-net pins. build.py keeps an escape ring clear of
  other parts around those ICs (plan.ESCAPE_RING).
- `finish.py` routes what Freerouting leaves open: a grid A* router on
  F.Cu and B.Cu with vias, reading the open connections from a DRC report.
- `patch_planes.py` gives plane-net pads that only sit in a pour island
  a via to their plane, and (from build.py) gives every pin escape.py
  had no room for a via with a bent stub. It checks every candidate
  against the board's real copper shapes with KiCad's own collision
  test, so it may put a via under a QFN body between the pins and the
  exposed pad (vias are tented).
- `astar.py` routes single connections on a finished board on a 0.05 mm
  grid over F.Cu and B.Cu, with the same real-shape checks and each net
  class's clearance. Ends can be pads, points on existing copper
  (`@x,y`), the nearest via of the net (`@via`), or a new via into the
  net's plane (`@plane`).
- `close.py` runs DRC, reads the open pairs and hands them to astar.py
  (and patch_planes.py for pour islands), for a few rounds.
- `handfix.py` applies plan.HAND_ROUTES (nudge a part, delete copper,
  draw a track or via) to a routed board, for fixes that need a human
  decision.
- `incr.py` locks all copper except some circles for a local Freerouting
  repair (`route.py --repair`). Freerouting 1.9 hung on such a board
  once, so it is not part of the pipeline.
- `silk.py` moves reference designators clear of pads, other silk and
  the board edge (hidden when there is no room), then deletes the
  footprint silk strokes that DRC flags. `--clean` runs one more round in
  place; repeat until it reports 0 flagged. R203/R204 are skipped on
  purpose (shared pad, waived in the .kicad_dru).
- `dangling.py` removes dangling track stubs and vias one at a time and
  keeps each removal only if DRC gets no worse.
- `projlib.py` copies every footprint, exactly as placed, into
  hardware/lib/<nickname>.pretty and writes a project fp-lib-table with
  the same nicknames. KiCad 10 lets project rows shadow global ones, so
  the schematic's footprint fields stay valid and the lib_footprint
  checks compare against these copies. Instances of one footprint must
  match; it reconciles silk differences by keeping only the strokes every
  instance has.
- `netlist.py` reads the KiCad netlist.

Coupon parts J701-J712 are marked "exclude from board" in the schematic,
so the netlist does not carry them. coupon.py defines the coupon by
itself and needs no netlist.

Once the board is edited by hand in KiCad, stop regenerating it. A
rebuild overwrites the board file.

Status (2026-12-21): fully routed, 0 errors in KiCad 10. The board in
hardware/ has hand edits after the last pipeline run: the L201 reroute,
29 dead vias removed, J604 pads 4 and 13 set to solid zone connection,
4 ISO_GND stitch vias, and 5 stub trims (LORA_NSS, MB_RX and RS485_DE at
U201, VISO at U502, a stray via on U402 XI). A rebuild loses those.
3D models point at ${KICAD10_3DMODEL_DIR}.

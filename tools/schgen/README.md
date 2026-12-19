# schgen: schematic generator for comm-bridge

- `design.py`  every part, its footprint, and the net on each pin (the intent, and the BOM source)
- `layout.py`  where each part sits on each sheet and how the wires run
- `pack.py`    sizes each block around its contents and tiles the blocks on the page: one margin to the frame, one gap between blocks, one padding inside, clear of the title block. The build fails if any of that is violated. It also checks the drawing rules: every pin and power symbol has at least one grid square of straight wire before a junction, bend or other part, no four-way junctions, and no text, part or wire on top of another
- `wgen.py`    writes KiCad 7 `.kicad_sch` files (wires, junctions, power symbols, labels)
- `kgen.py`    reads symbols from the KiCad libraries
- `build.py`   `python3 build.py ../../hardware` regenerates the sheets
- `verify.py`  `python3 verify.py out.net` checks a KiCad netlist against `design.py`
- `render.sh`  build + netlist check + PNG renders (needs kicad-cli and rsvg-convert)

`kgen.py` expects the KiCad symbol libraries at `/usr/share/kicad/symbols` (Linux).
On macOS set `KLIB` in `kgen.py` to
`/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols`.

Once the schematic is edited by hand in KiCad, stop regenerating it.

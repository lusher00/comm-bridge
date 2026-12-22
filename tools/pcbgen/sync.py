#!/usr/bin/env python3
"""Bring a routed board in line with a new netlist without moving what is already placed.

- Re-links every footprint to its symbol (path), and updates values.
- Swaps a footprint whose library id changed, keeping position, rotation and side.
- Adds new parts at a parking spot off the board (x 110 mm), for hand or plan placement.
- Sets pad nets from the netlist. Copper that touches a pad whose net changed is not rerouted
  here: every track and via of the old net that touches it is reported, and with --rip those
  items are removed so close.py can route the new connections.

Usage: python3 sync.py <in.kicad_pcb> <netlist.net> <out.kicad_pcb> [--rip]
"""
import os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netlist

MM = pcbnew.FromMM
FP_DIRS = ['/usr/share/kicad/footprints']


def load_fp(libid):
    lib, name = libid.split(':')
    for d in FP_DIRS:
        p = os.path.join(d, lib + '.pretty')
        if os.path.isdir(p):
            f = pcbnew.FootprintLoad(p, name)
            f.SetFPID(pcbnew.LIB_ID(lib, name))
            return f
    raise SystemExit(f'footprint {libid} not found')


def main(src, net, dst, rip=False):
    comps, nets = netlist.load(net)
    b = pcbnew.LoadBoard(src)
    netinfo = b.GetNetInfo()
    fps = {f.GetReference(): f for f in b.GetFootprints()}

    def net_item(name):
        if not name:
            return None
        n = b.FindNet(name)
        if n is None:
            n = pcbnew.NETINFO_ITEM(b, name)
            b.Add(n)
            print(f'  new net {name}')
        return n

    park = 0
    changed_pads = []
    for ref, c in sorted(comps.items()):
        if c.props.get('exclude_from_board') or ref not in fps and c.fp == '':
            continue
        f = fps.get(ref)
        if f is None:
            f = load_fp(c.fp)
            f.SetReference(ref)
            f.SetPosition(pcbnew.VECTOR2I(MM(160), MM(50 + 6 * park)))
            park += 1
            b.Add(f)
            fps[ref] = f
            print(f'  added {ref} {c.fp} (parked)')
        elif str(f.GetFPID().GetLibNickname()) == '' and str(f.GetFPID().GetLibItemName()) == c.fp.split(':')[1]:
            f.SetFPID(pcbnew.LIB_ID(*c.fp.split(':')))
        elif str(f.GetFPID().GetLibNickname()) + ':' + str(f.GetFPID().GetLibItemName()) != c.fp:
            nf = load_fp(c.fp)
            nf.SetReference(ref)
            if f.IsFlipped():
                nf.Flip(nf.GetPosition(), False)
            nf.SetPosition(f.GetPosition())
            nf.SetOrientation(f.GetOrientation())
            nf.Reference().SetVisible(f.Reference().IsVisible())
            b.Remove(f)
            b.Add(nf)
            fps[ref] = f = nf
            print(f'  swapped {ref} to {c.fp}')
        f.SetValue(c.value)
        f.SetPath(pcbnew.KIID_PATH(c.path))
        for p in f.Pads():
            want = c.pins.get(p.GetNumber(), '')
            have = p.GetNetname()
            if want != have and not (want == '' and have.startswith('unconnected')):
                n = net_item(want)
                if have:
                    changed_pads.append((ref, p.GetNumber(), have, want, p))
                if n is not None:
                    p.SetNet(n)
                else:
                    p.SetNetCode(0)
    for ref in sorted(set(fps) - set(comps)):
        if fps[ref].GetAttributes() & pcbnew.FP_BOARD_ONLY or ref.startswith('H'):
            continue
        print(f'  on board but not in netlist: {ref}')

    rips = []
    for ref, num, old, new, p in changed_pads:
        print(f'  {ref}.{num}: {old} -> {new}')
        for t in b.GetTracks():
            if t.GetNetname() != old:
                continue
            for L in (pcbnew.F_Cu, pcbnew.B_Cu):
                if t.IsOnLayer(L) and p.IsOnLayer(L) and \
                        t.GetEffectiveShape(L).Collide(p.GetEffectiveShape(L), 0):
                    rips.append(t)
                    break
    if rip:
        # only copper that touches a re-netted pad; dangling.py clears what is left hanging
        print(f'  ripping {len(rips)} tracks and vias')
        for t in rips:
            b.Remove(t)
    b.Save(dst)
    print(f'sync: {park} parts parked, {len(changed_pads)} pads changed net')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3], '--rip' in sys.argv)
    sys.stdout.flush()
    os._exit(0)

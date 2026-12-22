#!/usr/bin/env python3
"""Autoroute the placed board with Freerouting, then fill the zones.

Usage: python3 route.py [--repair] <in.kicad_pcb> <out.kicad_pcb> <freerouting.jar> [passes]
(--repair: <in> was prepared by incr.py; only its unlocked copper is replaced)
"""
import os, subprocess, sys, pcbnew

IMPORT = '''import sys, json; sys.path.insert(0, sys.argv[1]); import pcbnew, ses
b = pcbnew.LoadBoard(sys.argv[2])
repair = len(sys.argv) > 5
if repair:
    # local repair pass: the unlocked copper comes back from the session, maybe re-routed
    for t in list(b.GetTracks()):
        if not t.IsLocked():
            b.Remove(t)
print("imported tracks, vias:", ses.load(b, sys.argv[3]))
if repair:
    orig = set(tuple(k) for k in json.load(open(sys.argv[5])))
    def key(t):
        if t.GetClass() == 'PCB_VIA':
            return ('v', t.GetPosition().x, t.GetPosition().y)
        return ('t', t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t.GetLayer())
    for t in b.GetTracks():
        t.SetLocked(key(t) in orig)
b.Save(sys.argv[4])'''


def main():
    args = [a for a in sys.argv[1:] if a != '--repair']
    repair = '--repair' in sys.argv
    src, dst, jar = args[:3]
    passes = args[3] if len(args) > 3 else '20'
    work = os.path.splitext(dst)[0]
    dsn, ses = work + '.dsn', work + '.ses'
    # The router treats copper pours on signal layers as obstacles, so it gets a copy without them.
    r = pcbnew.LoadBoard(src)
    for z in list(r.Zones()):
        if not z.GetIsRuleArea() and (z.IsOnLayer(pcbnew.F_Cu) or z.IsOnLayer(pcbnew.B_Cu)):
            r.Remove(z)
    if not pcbnew.ExportSpecctraDSN(r, dsn):
        raise SystemExit('DSN export failed')
    if os.path.exists(ses):
        os.remove(ses)
    cmd = (['xvfb-run', '-a'] if os.path.basename(jar).startswith('fr-1') else []) + ['java', '-jar', jar, '-de', dsn, '-do', ses, '-mp', passes] + (['-mt', '1'] if os.path.basename(jar).startswith('fr-2') else [])
    print(' '.join(cmd))
    subprocess.run(cmd, check=False, stdout=open(work + '.route.log', 'w'), stderr=subprocess.STDOUT)
    if not os.path.exists(ses):
        raise SystemExit('router produced no session file, see ' + work + '.route.log')
    # Import in a fresh process: after a DSN export, boards in this process are unusable (KiCad 7 SWIG).
    here = os.path.dirname(os.path.abspath(__file__))
    subprocess.run([sys.executable, '-c', IMPORT, here, src, ses, dst] + ([src + '.locks'] if repair else []), check=True)
    # Fill in a fresh process: filling a board that was just edited from Python crashes KiCad 7.
    subprocess.run([sys.executable, '-c', 'import pcbnew,sys; b=pcbnew.LoadBoard(sys.argv[1]); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); print("unconnected:", b.GetConnectivity().GetUnconnectedCount(False)); b.Save(sys.argv[1])', dst], check=True)

if __name__ == '__main__':
    main()

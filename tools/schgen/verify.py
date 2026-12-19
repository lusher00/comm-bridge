"""Compare a KiCad netlist against the intent in design.py.
python3 verify.py <netlist>   (parts absent from the netlist are skipped and counted)"""
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design
net = open(sys.argv[1]).read()
actual = {}
for m in re.finditer(r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)(?=\n    \(net |\Z)', net, re.S):
    for n in re.finditer(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', m.group(2)):
        actual[(n.group(1), n.group(2))] = m.group(1)
present = {r for r, _ in actual}
want, skipped = {}, set()
for s, p in design.proj.all_parts():
    if p.ref not in present:
        if p.nets: skipped.add(p.ref)
        continue
    for pin, n in p.nets.items():
        if n == 'NC': continue
        want.setdefault(n, []).append((p.ref, pin))
errs = 0
a2w = {}
for n, nodes in want.items():
    acts = {actual.get(k, 'MISSING') for k in nodes}
    if len(acts) != 1 or 'MISSING' in acts:
        detail = {a: [k for k in nodes if actual.get(k, 'MISSING') == a] for a in acts}
        print('SPLIT', n, detail); errs += 1
    for a in acts:
        a2w.setdefault(a, set()).add(n)
for a, ws in a2w.items():
    if len(ws) > 1: print('MERGED', a, ws); errs += 1
# NC pins must be alone
for s, p in design.proj.all_parts():
    for pin, n in p.nets.items():
        if n == 'NC' and (p.ref, pin) in actual and not actual[(p.ref, pin)].startswith('unconnected'):
            print('NC pin connected', p.ref, pin, actual[(p.ref, pin)]); errs += 1
print('nets checked', len(want), 'parts not drawn yet', len(skipped), 'errors', errs)

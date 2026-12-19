import re, sys
sys.argv=[sys.argv[0]]+sys.argv[1:]
import design
net = open(sys.argv[1]).read()
actual = {}
for m in re.finditer(r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)(?=\n    \(net |\Z)', net, re.S):
    name = m.group(1)
    for n in re.finditer(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', m.group(2)):
        actual[(n.group(1), n.group(2))] = name
# intended: group pins by net, check each intended net maps to exactly one actual net and vice versa
want = {}
for s, p in design.proj.all_parts():
    for pin, n in p.nets.items():
        if n == 'NC': continue
        want.setdefault(n, []).append((p.ref, pin))
errs = 0
a2w = {}
for n, nodes in want.items():
    acts = {actual.get(k, 'MISSING') for k in nodes}
    if len(acts) != 1 or 'MISSING' in acts:
        print('SPLIT', n, acts); errs += 1
    for a in acts:
        a2w.setdefault(a, set()).add(n)
for a, ws in a2w.items():
    if len(ws) > 1: print('MERGED', a, ws); errs += 1
print('nets intended', len(want), 'errors', errs)

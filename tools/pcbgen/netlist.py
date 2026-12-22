"""Minimal reader for the KiCad s-expression netlist exported from the schematic."""
import re

def _tokens(s):
    for m in re.finditer(r'\(|\)|"((?:[^"\\]|\\.)*)"|[^\s()"]+', s):
        t = m.group(0)
        yield ('str', m.group(1).replace('\\"', '"').replace('\\\\', '\\')) if t.startswith('"') else t

def parse(s):
    stack, cur = [], []
    for t in _tokens(s):
        if t == '(':
            stack.append(cur); cur = []
        elif t == ')':
            done = cur; cur = stack.pop(); cur.append(done)
        else:
            cur.append(t[1] if isinstance(t, tuple) else t)
    return cur[0]

def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]

def first(node, key, default=None):
    r = find(node, key)
    return r[0][1] if r and len(r[0]) > 1 else default

class Comp:
    def __init__(self, ref, value, fp, sheet, props, path=""):
        self.path = path
        self.ref, self.value, self.fp, self.sheet, self.props = ref, value, fp, sheet, props
        self.pins = {}  # pad number -> net name
    @property
    def dnp(self):
        """Not fitted by the assembler, or a part that is tuned by hand: needs room for an iron."""
        words = self.value.upper().replace('(', ' ').replace(')', ' ').split()
        return 'dnp' in self.props or any(w in ('NP', 'DNP', 'TUNE', 'REF') for w in words)

def load(path):
    root = parse(open(path).read())
    comps = {}
    for c in find(find(root, 'components')[0], 'comp'):
        sp = find(c, 'sheetpath')
        sheet = first(sp[0], 'names', '/') if sp else '/'
        props = {first(p, 'name'): first(p, 'value', '') for p in find(c, 'property')}
        path = (first(sp[0], 'tstamps', '/') if sp else '/') + first(c, 'tstamps', '')
        comps[first(c, 'ref')] = Comp(first(c, 'ref'), first(c, 'value', ''), first(c, 'footprint', ''), sheet, props, path)
    nets = {}
    for n in find(find(root, 'nets')[0], 'net'):
        name = first(n, 'name')
        nodes = [(first(x, 'ref'), first(x, 'pin')) for x in find(n, 'node')]
        nets[name] = nodes
        for r, p in nodes:
            comps[r].pins[p] = name
    return comps, nets

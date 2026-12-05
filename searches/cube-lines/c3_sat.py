#!/usr/bin/env python3
"""c3_sat.py SIDE SYM K [--solver NAME] [--out FILE]

Asks a SAT solver whether the SIDE^3 grid holds K points, no three on a line, in a set that one symmetry of order
two maps to itself. SYM: none | inv | mx | dxy | hz | hd (as in c3.c). One variable for each orbit of the symmetry
(a pair of cells, or a cell the symmetry fixes); one clause for each three cells on a line; at least K points.
Prints SAT with the points (and writes them to --out), or UNSAT. An UNSAT here is one solver's word, with no proof
kept: it would need a second solver or a checked proof before anyone relied on it. Run it under `timeout`."""
import itertools, json, sys, time
from math import gcd
from pysat.solvers import Solver
from pysat.card import CardEnc, EncType

def main():
    a = sys.argv[1:]; n = int(a[0]); sym = a[1]; K = int(a[2]); m = n - 1
    name = a[a.index("--solver") + 1] if "--solver" in a else "cadical195"
    out = a[a.index("--out") + 1] if "--out" in a else None
    cells = list(itertools.product(range(n), repeat=3)); idx = {c: i for i, c in enumerate(cells)}
    image = {"none": lambda x, y, z: (x, y, z), "inv": lambda x, y, z: (m - x, m - y, m - z), "mx": lambda x, y, z: (m - x, y, z),
             "dxy": lambda x, y, z: (y, x, z), "hz": lambda x, y, z: (m - x, m - y, z), "hd": lambda x, y, z: (y, x, m - z)}[sym]
    orb = [min(i, idx[image(*c)]) for i, c in enumerate(cells)]; reps = sorted(set(orb)); var = {o: k + 1 for k, o in enumerate(reps)}; top = len(reps)
    size = {o: sum(1 for i in range(len(cells)) if orb[i] == o) for o in reps}
    h = m // 2; lines = []
    for d in itertools.product(range(-h, h + 1), repeat=3):
        if d == (0, 0, 0) or gcd(gcd(abs(d[0]), abs(d[1])), abs(d[2])) != 1 or next(t for t in d if t) < 0: continue
        for c in cells:
            p = tuple(c[i] - d[i] for i in range(3))
            if all(0 <= t < n for t in p): continue
            line = []; q = c
            while all(0 <= t < n for t in q): line.append(idx[q]); q = tuple(q[i] + d[i] for i in range(3))
            if len(line) >= 3: lines.append(line)
    s = Solver(name=name); seen = set()
    for line in lines:
        for t in itertools.combinations(line, 3):
            key = tuple(sorted({orb[i] for i in t}))
            if key in seen: continue
            seen.add(key); s.add_clause([-var[o] for o in key])
    lits = []
    for o in reps:
        lits.append(var[o])
        if size[o] == 2: top += 1; s.add_clause([-var[o], top]); s.add_clause([var[o], -top]); lits.append(top)   # a pair counts twice
    card = CardEnc.atleast(lits=lits, bound=K, top_id=top, encoding=EncType.totalizer)
    for c in card.clauses: s.add_clause(c)
    print("side %d, sym %s: %d lines, %d orbits (%d pairs), %d clauses on lines; asking for %d points; solver %s" % (n, sym, len(lines), len(reps), sum(v == 2 for v in size.values()), len(seen), K, name), flush=True)
    t0 = time.time(); ans = s.solve()
    if not ans: print("UNSAT after %.0f s" % (time.time() - t0), flush=True); return
    model = set(l for l in s.get_model() if l > 0); pts = [list(cells[i]) for i in range(len(cells)) if var[orb[i]] in model]
    print("SAT after %.0f s: %d points" % (time.time() - t0, len(pts)), flush=True); print(json.dumps({"points": pts}), flush=True)
    if out: json.dump({"points": pts}, open(out, "w"))

if __name__ == "__main__": main()

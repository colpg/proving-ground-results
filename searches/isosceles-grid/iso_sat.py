#!/usr/bin/env python3
"""iso_sat.py SIDE SYM K [--extra E] [--solver NAME] [--out FILE]

Asks a SAT solver for a set of points in the SIDE by SIDE grid with no isosceles triple (from each point all
distances to the others differ), inside a class of symmetric sets.

  SYM   none | my (mirror y -> SIDE-1-y) | mx | d2 (both mirrors) | rot (half turn) | diag (mirror x <-> y)
  K     the number of ORBITS wanted (for `none`: points)
  --extra E   besides K whole orbits, exactly E single points that need no partner (the set then has
              K * orbit size + E points); the cells of a chosen orbit may not be extras

Prints sat with the points (and writes them as JSON to --out), or unsat. Meant to be run under `timeout`:
the solver cannot be interrupted from Python."""
import itertools, json, sys, time
from pysat.solvers import Solver
from pysat.card import CardEnc, EncType

def main():
    a = sys.argv[1:]; n = int(a[0]); sym = a[1]; K = int(a[2])
    E = int(a[a.index("--extra") + 1]) if "--extra" in a else 0
    name = a[a.index("--solver") + 1] if "--solver" in a else "cadical195"
    out = a[a.index("--out") + 1] if "--out" in a else None
    t0 = time.time(); N = n * n; cell = lambda x, y: x * n + y
    image = {"none": lambda x, y: [(x, y)], "my": lambda x, y: [(x, y), (x, n - 1 - y)], "mx": lambda x, y: [(x, y), (n - 1 - x, y)],
             "d2": lambda x, y: [(x, y), (x, n - 1 - y), (n - 1 - x, y), (n - 1 - x, n - 1 - y)], "rot": lambda x, y: [(x, y), (n - 1 - x, n - 1 - y)],
             "diag": lambda x, y: [(x, y), (y, x)]}[sym]
    orb = [0] * N; members = {}
    for x in range(n):
        for y in range(n):
            o = min(cell(*p) for p in image(x, y)); orb[cell(x, y)] = o; members.setdefault(o, set()).add(cell(x, y))
    full = max(len(m) for m in members.values()); ids = sorted(members); var = {o: i + 1 for i, o in enumerate(ids)}; top = len(ids)
    small = [o for o in ids if len(members[o]) < full]          # an orbit that meets the mirror: never a whole orbit here
    if E:
        ext = {c: top + 1 + c for c in range(N)}; pv = {c: top + N + 1 + c for c in range(N)}; top += 2 * N
    s = Solver(name=name)
    for o in small: s.add_clause([-var[o]])
    lit = (lambda c: pv[c]) if E else (lambda c: var[orb[c]])
    if E:
        for c in range(N):
            o, e, p = var[orb[c]], ext[c], pv[c]
            s.add_clause([-o, p]); s.add_clause([-e, p]); s.add_clause([-p, o, e]); s.add_clause([-o, -e])
    seen = set(); count = 0
    for px in range(n):
        for py in range(n):
            cls = {}
            for qx in range(n):
                for qy in range(n):
                    if (qx, qy) != (px, py): cls.setdefault((px - qx) ** 2 + (py - qy) ** 2, []).append(cell(qx, qy))
            p = cell(px, py)
            for group in cls.values():
                for q, r in itertools.combinations(group, 2):
                    if E or sym == "none": s.add_clause([-lit(p), -lit(q), -lit(r)]); count += 1; continue
                    key = tuple(sorted({orb[p], orb[q], orb[r]}))
                    if key in seen: continue
                    seen.add(key); s.add_clause([-var[o] for o in key]); count += 1
    del seen
    orbit_lits = [var[o] for o in ids if o not in small]
    card = CardEnc.atleast(lits=orbit_lits, bound=K, top_id=top, encoding=EncType.totalizer); top = max(top, card.nv)
    for c in card.clauses: s.add_clause(c)
    if E:
        for enc in (CardEnc.atleast(lits=[ext[c] for c in range(N)], bound=E, top_id=top, encoding=EncType.seqcounter),):
            top = max(top, enc.nv); [s.add_clause(c) for c in enc.clauses]
        enc = CardEnc.atmost(lits=[ext[c] for c in range(N)], bound=E, top_id=top, encoding=EncType.seqcounter); top = max(top, enc.nv); [s.add_clause(c) for c in enc.clauses]
    print("side %d sym %s: %d orbits of %d cells, want %d orbits + %d extra = %d points; %d clauses on triples; built in %.0f s; solver %s" % (
        n, sym, len(orbit_lits), full, K, E, K * full + E, count, time.time() - t0, name), flush=True)
    t1 = time.time(); ans = s.solve()
    if not ans: print("UNSAT after %.0f s" % (time.time() - t1), flush=True); return
    m = set(l for l in s.get_model() if l > 0)
    cells = sorted(c for c in range(N) if lit(c) in m); pts = [[c // n, c % n] for c in cells]
    print("SAT after %.0f s: %d points" % (time.time() - t1, len(pts)), flush=True); print(json.dumps(pts), flush=True)
    if out: json.dump(pts, open(out, "w"))

if __name__ == "__main__": main()

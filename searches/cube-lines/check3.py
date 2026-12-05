#!/usr/bin/env python3
"""check3.py [--side N] [--count K] [--extend] < points.json

My own check of a set of points in the N^3 grid, sharing nothing with Lean, with the goal's tools or with the search
program. Reads JSON: a list [[x, y, z], ...] or {"points": [...]}. Says whether every point is in 0..N-1 cubed, the
points are distinct, and no three lie on a line (the cross product of the two differences is tested for every
triple, in exact integers). With --extend it lists the cells that could still be added.
Exit 0 when the set is good (and has K points if --count is given), 1 otherwise."""
import json, sys
from itertools import combinations

def collinear(a, b, c):
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2]); v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    return u[1] * v[2] - u[2] * v[1] == 0 and u[2] * v[0] - u[0] * v[2] == 0 and u[0] * v[1] - u[1] * v[0] == 0

def bad(pts): return [t for t in combinations(pts, 3) if collinear(*t)]

def main():
    a = sys.argv[1:]; side = 7; count = None
    if "--side" in a: side = int(a[a.index("--side") + 1])
    if "--count" in a: count = int(a[a.index("--count") + 1])
    d = json.load(sys.stdin); pts = [tuple(p) for p in (d["points"] if isinstance(d, dict) else d)]
    ok = True
    if any(len(p) != 3 or any(type(t) is not int for t in p) for p in pts): print("a point is not three integers"); ok = False
    outside = [p for p in pts if not all(0 <= t < side for t in p)]
    if outside: print("outside the grid:", outside[:5]); ok = False
    if len(set(pts)) != len(pts): print("a point is listed twice"); ok = False
    b = bad(pts) if ok else []
    if b: print("%d collinear triple(s), the first: %s" % (len(b), b[0])); ok = False
    if count is not None and len(pts) != count: print("has %d points, not %d" % (len(pts), count)); ok = False
    print("%d points, side %d: %s" % (len(pts), side, "GOOD" if ok else "NOT GOOD"))
    if ok and "--extend" in a:
        have = set(pts); more = [q for q in ((x, y, z) for x in range(side) for y in range(side) for z in range(side)) if q not in have and not any(collinear(q, s, t) for s, t in combinations(pts, 2))]
        print("cells that could be added: %d %s" % (len(more), more[:10]))
    sys.exit(0 if ok else 1)

if __name__ == "__main__": main()

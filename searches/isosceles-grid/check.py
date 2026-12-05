#!/usr/bin/env python3
"""check.py [--side N] [--count K] [--extend] < points.json

My own check of a set of grid points, sharing nothing with Lean or with the goal's tools. Reads a JSON list
[[x, y], ...] on standard input. Says whether: every point is in 0..N-1 squared, the points are distinct, and from
every point the squared distances to all the others are pairwise different (so no isosceles triangle, the
flat one with a midpoint included). With --extend it also lists the grid points that could be added.
Exit 0 when the set is good (and has K points if --count is given), 1 otherwise."""
import json, sys

def bad_triples(pts):
    out = []
    for i, p in enumerate(pts):
        seen = {}
        for j, q in enumerate(pts):
            if i == j: continue
            d = (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2
            if d in seen: out.append((p, seen[d], q, d))
            else: seen[d] = q
    return out

def main():
    a = sys.argv[1:]; side = 32; count = None
    if "--side" in a: side = int(a[a.index("--side") + 1])
    if "--count" in a: count = int(a[a.index("--count") + 1])
    pts = [tuple(p) for p in json.load(sys.stdin)]
    ok = True
    if any(len(p) != 2 or type(p[0]) is not int or type(p[1]) is not int for p in pts): print("a point is not a pair of integers"); ok = False
    outside = [p for p in pts if not (0 <= p[0] < side and 0 <= p[1] < side)]
    if outside: print("outside the grid:", outside[:5]); ok = False
    if len(set(pts)) != len(pts): print("a point is listed twice"); ok = False
    bad = bad_triples(pts)
    if bad: print("%d equal pair(s) of distances, the first: apex %s, to %s and %s, squared distance %d" % (len(bad), *bad[0])); ok = False
    if count is not None and len(pts) != count: print("has %d points, not %d" % (len(pts), count)); ok = False
    print("%d points, side %d: %s" % (len(pts), side, "GOOD" if ok else "NOT GOOD"))
    if ok and "--extend" in a:
        have = set(pts); more = [(x, y) for x in range(side) for y in range(side) if (x, y) not in have and not bad_triples(pts + [(x, y)])]
        print("points that could be added: %d %s" % (len(more), more[:20]))
    sys.exit(0 if ok else 1)

if __name__ == "__main__": main()

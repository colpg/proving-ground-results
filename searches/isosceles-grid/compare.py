#!/usr/bin/env python3
"""compare.py FILE...: for each set of points (a JSON list), checks it with check.py's own test and says whether it is
one of the two published 58-point sets up to the eight symmetries of the square, and how many points it shares
with the nearest image of each."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from check import bad_triples
m = 31
SYM = [lambda x, y: (x, y), lambda x, y: (m - x, y), lambda x, y: (x, m - y), lambda x, y: (m - x, m - y), lambda x, y: (y, x), lambda x, y: (m - y, x), lambda x, y: (y, m - x), lambda x, y: (m - y, m - x)]
known = {k: set(map(tuple, json.load(open(os.path.join(HERE, "known58_%s.json" % k))))) for k in "ab"}
seen = {}
for name in sys.argv[1:]:
    pts = [tuple(p) for p in json.load(open(name))]; S = set(pts)
    good = len(S) == len(pts) and all(0 <= x <= m and 0 <= y <= m for x, y in pts) and not bad_triples(pts)
    canon = min(tuple(sorted(f(*p) for p in S)) for f in SYM)
    near = {k: max(len({f(*p) for p in S} & K) for f in SYM) for k, K in known.items()}
    first = seen.setdefault(canon, name)
    print("%s: %d points, %s | shares %d with a, %d with b%s" % (os.path.basename(name), len(pts), "GOOD" if good else "NOT GOOD", near["a"], near["b"], "" if first == name else " | same set as " + os.path.basename(first)))
print("%d file(s), %d different set(s) up to symmetry" % (len(sys.argv) - 1, len(seen)))

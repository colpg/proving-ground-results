#!/usr/bin/env python3
"""compare3.py MINSIZE FILE...: for each set of at least MINSIZE points among the files (JSON {"points": [...]} or a
list), checks it with check3.py's own test and says whether it is the published 74-point set (known74.json beside
this file) up to the 48 symmetries of the cube, and how many points it shares with the nearest image of it.
Ends with the number of different sets up to symmetry."""
import itertools, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from check3 import bad
m = 6
SYM = [(perm, sg) for perm in itertools.permutations(range(3)) for sg in itertools.product((0, 1), repeat=3)]
def act(g, p): perm, sg = g; return tuple(m - p[perm[i]] if sg[i] else p[perm[i]] for i in range(3))
known = set(map(tuple, json.load(open(os.path.join(HERE, "known74.json")))["points"]))
seen = {}; minsize = int(sys.argv[1])
for name in sys.argv[2:]:
    d = json.load(open(name)); pts = [tuple(p) for p in (d["points"] if isinstance(d, dict) else d)]
    if len(pts) < minsize: continue
    S = set(pts); good = len(S) == len(pts) and all(0 <= t <= m for p in pts for t in p) and not bad(pts)
    canon = min(tuple(sorted(act(g, p) for p in S)) for g in SYM)
    share = max(len({act(g, p) for p in S} & known) for g in SYM)
    own = sum(1 for g in SYM if {act(g, p) for p in S} == S)
    first = seen.setdefault(canon, name)
    print("%s: %d points, %s | shares %d with the published 74 | %d symmetries of its own%s" % (os.path.basename(name), len(pts), "GOOD" if good else "NOT GOOD", share, own, "" if first == name else " | same as " + os.path.basename(first)))
print("%d different set(s) of %d or more points, up to the cube's symmetries" % (len(seen), minsize))

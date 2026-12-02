#!/usr/bin/env python3
"""count_splices.py [RECORD_DIR]      re-derives "splices tried" in decisions.json from the list alone.

For a circuit D of the list and a new input, the search (`extensions` in the record's splice.py) tries: every pair of
wires (sA <= sB) the two new gates stand on; when both stand on one wire, also the two orders in which one reads the
other; every set RA of the places that read sA to read the first new gate instead, and every set RB of the places left
on sB for the second (a new gate must be read by something); and 36 choices of what the two gates are (complement or
not, and 0, 1 or the opposite where the new input has its other value: 2 * 3 * 2 * 3).
So the count depends only on how many places read each wire. A twin has the wiring of its circuit, so it has the same
count. This counts without evaluating anything and compares the total with the record. Reads only."""
import itertools, json, os, sys
rec = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, rec); os.environ["SPLICE_FAMILY"] = "thr"
import splice
splice.FAMILY = "thr"
L = json.load(open(os.path.join(rec, "list_at_least_2_of_5.json"))); D = json.load(open(os.path.join(rec, "decisions.json")))
m = 5
def count(d):
    Lg = len(d); readers = {w: 0 for w in range(m + Lg)}
    for t, a, b in d: readers[a] += 1; readers[b] += 1
    readers[m + Lg - 1] += 1                                   # the output is a place too
    total = 0
    for sA in range(m + Lg):
        for sB in range(sA, m + Lg):
            for chain in ((0, 1, 2) if sA == sB else (0,)):
                for ka in range(readers[sA] + 1):              # RA has ka places
                    if ka == 0 and chain != 2: continue
                    nA = len(list(itertools.combinations(range(readers[sA]), ka)))
                    left = readers[sB] - ka if sA == sB else readers[sB]
                    nB = sum(len(list(itertools.combinations(range(left), kb))) for kb in range(left + 1) if not (kb == 0 and chain != 1))
                    total += nA * nB * 36
    return total
tot = circ = 0; per = []
for d in L["circuits"]:
    d = [tuple(g) for g in d]; tw = sum(1 for _ in splice.twins(m, d)); c = count(d); per.append(c); tot += tw * c; circ += tw
print("circuits of the list: %d | with twins: %d | splices counted: %s | per circuit: least %s, most %s, %d different values" % (len(L["circuits"]), circ, format(tot, ","), format(min(per), ","), format(max(per), ","), len(set(per))))
for row in D: print("record, %s: with twins %d, splices %s -> %s" % (row["function"], row["circuits_tried_with_twins"], format(row["splices_tried"], ","), "SAME" if (row["circuits_tried_with_twins"], row["splices_tried"]) == (circ, tot) else "DIFFERENT"))
print("the total is 36 times", tot // 36, "| remainder", tot % 36)

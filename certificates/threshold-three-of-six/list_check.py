#!/usr/bin/env python3
"""list_check.py LIST        check one of the lists of this directory against what the file says of itself

    python3 list_check.py list_at_least_2_of_5.json
    python3 list_check.py list_0_or_3_of_5.json
    python3 list_check.py list_exactly_1_of_5.json

The function is read from the file's `family` and `r`, on its `n` inputs:
  thr    at least r inputs are true
  mod3   the number of true inputs leaves remainder r when divided by 3
  sym    r is the function's list of values as bits: bit j is its value when j inputs are true (2 = exactly one)

It checks that the list is not empty and holds as many circuits as it says; that every circuit has the stated number
of gates, each reading two earlier wires; that it computes the function at its last wire on every input; that no two
listed circuits are of one kind; and that no two listed circuits are twins of each other, so that the list holds one
circuit of each family of twins. It prints how many kinds there are once every twin is written out. Exit 0 if all of
that holds.

The evaluation is written out here and uses nothing of splice.py. The kinds and the twins are splice.py's
(canonical_exact, twins): inputs renamed, gates reordered, a gate's two wires exchanged, inner wires complemented;
twins kept apart. That form compares what the wires compute, so it is the same as rewriting a circuit by those moves
only where no two wires of a circuit compute the same function or opposite ones, and no gate is constant or a copy of
a wire. A review of 2026-12-23 found no such circuit in list_0_or_3_of_5.json and list_exactly_1_of_5.json.

What it does not check: that the list is complete, which is the claim of the runs that made it; the words in
`function`; and the count with twins against anything, since the file does not state it.
Standard library only."""
import json, os, sys


def wanted(family, n, r):
    if family == "thr": return lambda k: k >= r
    if family == "mod3": return lambda k: k % 3 == r
    if family == "sym": return lambda k: bool((r >> k) & 1)
    return None


def value(n, gates, x):
    w = [(x >> i) & 1 for i in range(n)]
    for table, a, b in gates:
        w.append((table >> (2 * w[a] + w[b])) & 1)
    return w[-1]


def well_formed(n, gates, size):
    if not isinstance(gates, list) or len(gates) != size: return False
    for k, g in enumerate(gates):
        if not (isinstance(g, (list, tuple)) and len(g) == 3 and all(isinstance(v, int) and not isinstance(v, bool) for v in g)): return False
        if not (0 <= g[0] <= 15 and 0 <= g[1] < n + k and 0 <= g[2] < n + k): return False
    return True


def main(argv):
    if len(argv) != 1:
        print(__doc__); return 2
    os.environ.setdefault("SPLICE_FAMILY", "thr")        # splice.py reads a family when it is loaded; nothing used here depends on it
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import splice
    d = json.load(open(argv[0])); n, size, circuits = d["n"], d["gates"], d["circuits"]
    f = wanted(d["family"], n, d["r"])
    if f is None or not isinstance(circuits, list) or not circuits:
        print("WRONG: no circuits, or a family this script does not know"); return 1
    right = lambda gates: all(value(n, gates, x) == f(bin(x).count("1")) for x in range(1 << n))
    problems = []
    if d.get("shapes") != len(circuits): problems.append("the file says %r circuits and holds %d" % (d.get("shapes"), len(circuits)))
    bad_form = sum(not well_formed(n, c, size) for c in circuits)
    if bad_form: problems.append("%d circuits are not %d gates on earlier wires" % (bad_form, size))
    else:
        wrong = sum(not right(c) for c in circuits)
        if wrong: problems.append("%d circuits compute another function" % wrong)
        kinds = {splice.canonical_exact(n, [tuple(g) for g in c]) for c in circuits}
        if len(kinds) != len(circuits): problems.append("%d circuits, %d kinds: some circuit is listed twice" % (len(circuits), len(kinds)))
        whole = set(); wrong_twins = 0; shared = 0
        for c in circuits:
            family = {splice.canonical_exact(n, t) for t in splice.twins(n, [tuple(g) for g in c])}
            wrong_twins += sum(not right(t) for t in splice.twins(n, [tuple(g) for g in c]))
            shared += bool(family & whole)
            whole |= family
        if wrong_twins and not wrong: problems.append("%d twins compute another function" % wrong_twins)
        if shared and len(kinds) == len(circuits): problems.append("%d listed circuits are twins of circuits listed before them" % shared)
        print("%s: %d circuits of %d gates on %d inputs (family %s, r = %d); %d kinds with every twin written out" % (
            os.path.basename(argv[0]), len(circuits), size, n, d["family"], d["r"], len(whole)))
    for p in problems: print("WRONG: " + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

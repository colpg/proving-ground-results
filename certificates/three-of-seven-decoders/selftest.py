#!/usr/bin/env python3
"""selftest.py DECODERS_JSON OUT_JSON [--seed N]

Three tests of exact.py, the program that writes the formulas. A "no" from a solver is only worth something if the formula
asks the right question, and the four additions in exact.py could each, if wrong, turn a "yes" into a "no".

  1. Against counting by hand. For small cases the smallest number of gates is found here by a method that shares nothing
     with the formula: start from the given wires and grow sets of gate functions one gate at a time, keeping every set
     reached, up to a number of gates. Then the formula is asked the same thing through the solver, and both must agree for
     every number of gates: "none" below the smallest size and "found" at it. Cases: every function of 3 bits, a sample of the
     functions of 4 bits, a sample of 5 bits, and samples in which some gates are given in advance, as in the completion
     question.
  1b. With and without the additions. For random functions of 4 bits whose smallest size is 3, 4 or 5 gates, some with gates
     given in advance, the question is asked twice through the solver: with the four additions, and with a plain formula that
     has none of them. Both must put the smallest size at the same number. This reaches sizes where the order of the gates
     matters and where the counting above is too slow.
  2. The known answer satisfies the formula. Each answer's own decoder of eight gates is brought into the form the four
     additions ask for (complement a gate that is 1 on row 0 and repair its readers; put the gates in the fixed order), and
     then every clause of the formula for eight gates is evaluated on it, for both questions. So the additions do not shut
     out the circuit that is known to exist.
  3. The formula can say no for a reason: with one row of the decoder's table flipped, the same eight gates no longer
     satisfy it.

Writes the counts to OUT_JSON and stops at the first disagreement. Needs `cadical` on the path. Standard library only."""
import itertools, json, os, random, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import exact

NONTRIVIAL = [t for t in range(16) if t not in (0, 15, 3, 12, 5, 10)]


def apply(table, a, b, rows):
    """The function of a gate, from the functions a and b of its two wires, all as integers with one bit for each row."""
    full = (1 << rows) - 1; na, nb = a ^ full, b ^ full; out = 0
    if table & 1: out |= na & nb
    if table & 2: out |= na & b
    if table & 4: out |= a & nb
    if table & 8: out |= a & b
    return out


def smallest(wires, rows, most):
    """For every function reachable with at most `most` added gates: the smallest number of added gates. A function and its
    complement need the same number, so each is kept in the form that is 0 on row 0."""
    full = (1 << rows) - 1; norm = lambda f: f ^ full if f & 1 else f
    given = {norm(w) for w in wires}; best = {}; level = {frozenset()}
    for size in range(1, most + 1):
        nxt = set()
        for S in level:
            pool = list(wires) + sorted(S)
            for a, b in itertools.combinations(pool, 2):
                for table in NONTRIVIAL:
                    g = norm(apply(table, a, b, rows))
                    if g == 0 or g in given or g in S: continue
                    if g not in best: best[g] = size
                    if size < most: nxt.add(S | {g})
        level = nxt
    return best


def ask(wires, target, rows, r, plain=False):
    """'found' or 'none' from the solver for r gates; a found circuit is evaluated before it is believed."""
    n, clauses, layout = exact.encode(wires, target, rows, r, plain=plain)
    with tempfile.NamedTemporaryFile("w", suffix=".cnf", delete=False) as f:
        f.write(exact.dimacs(n, clauses, [])); path = f.name
    p = subprocess.run(["cadical", "-q", path], capture_output=True, text=True); os.remove(path)
    if p.returncode == 20: return "none"
    assert p.returncode == 10, p.returncode
    true_vars = {int(v) for line in p.stdout.split("\n") if line.startswith("v ") for v in line.split()[1:] if int(v) > 0}
    assert exact.right(wires, target, rows, exact.decode(layout, true_vars)); return "found"


def compare(label, wires, rows, most, targets, best):
    full = (1 << rows) - 1; norm = lambda f: f ^ full if f & 1 else f; asked = 0
    for f in targets:
        c = best.get(norm(f))
        for r in range(1, most + 1):
            want = "none" if (c is None or r < c) else "found"
            if c is not None and r > c: break                                   # above the smallest size the formula's "all gates read" may or may not hold
            got = ask(wires, f, rows, r); asked += 1
            assert got == want, (label, "function %x" % f, "gates", r, "counting says", want, "the formula says", got)
    return {"case": label, "functions": len(targets), "questions": asked, "most_gates": most}


def both_ways(label, draw, wanted, count, most):
    """Draws functions until `count` of them have a smallest size in `wanted` by the formula with the four additions (asked
    from 1 gate up). For each of those the plain formula, which has none of the additions, must say the same: no circuit one
    gate below, and one at that size."""
    sizes = {}; drawn = 0
    while sum(sizes.values()) < count:
        wires, rows, target = draw(); drawn += 1
        with_ = next((r for r in range(1, most + 1) if ask(wires, target, rows, r) == "found"), None)
        if with_ not in wanted: continue
        below = ask(wires, target, rows, with_ - 1, plain=True) if with_ > 1 else "none"
        at = ask(wires, target, rows, with_, plain=True)
        assert (below, at) == ("none", "found"), (label, "function %x" % target, "with the additions the smallest size is", with_, "the plain formula says", below, "below and", at, "at it")
        sizes[with_] = sizes.get(with_, 0) + 1
    return {"case": label, "functions": count, "drawn": drawn, "smallest_sizes": {str(k): v for k, v in sorted(sizes.items())}}


def canonical(wires, rows, gates):
    """A circuit's added gates, brought into the form of the four additions of exact.py. Returns (table, j, k) with j < k."""
    W = len(wires); r = len(gates); g = [list(x) for x in gates]
    assert all(a != b for t, a, b in g)
    # row 0: complement every gate but the last that is 1 there, and repair its readers
    vals = [(w & 1) for w in wires]
    for i, (t, a, b) in enumerate(g):
        v = (t >> (2 * vals[a] + vals[b])) & 1
        if v and i < r - 1:
            g[i][0] = t ^ 15; v = 0
            for i2 in range(i + 1, r):
                t2, a2, b2 = g[i2]
                if a2 == W + i: t2 = ((t2 & 3) << 2) | ((t2 >> 2) & 3)           # swap the rows with a = 0 and a = 1
                if b2 == W + i: t2 = ((t2 & 5) << 1) | ((t2 >> 1) & 5)           # swap the rows with b = 0 and b = 1
                g[i2][0] = t2
        vals.append(v)
    # the fixed order: among the gates whose wires are placed, the earliest pair first; the output gate last
    placed = {j: j for j in range(W)}; order = []; left = set(range(r - 1))
    key = lambda i: tuple(sorted((placed[g[i][1]], placed[g[i][2]]), reverse=True))  # second wire first, as exact.py orders pairs
    while left:
        ready = [i for i in left if g[i][1] in placed and g[i][2] in placed]; i = min(ready, key=lambda i: (key(i), i))
        placed[W + i] = W + len(order); order.append(i); left.remove(i)
    placed[W + r - 1] = W + r - 1; order.append(r - 1)
    out = []
    for i in order:
        t, a, b = g[i]; a, b = placed[a], placed[b]
        if a > b: a, b, t = b, a, (t & 9) | ((t & 2) << 1) | ((t & 4) >> 1)       # swap the two wires: swap table bits 1 and 2
        out.append((t, a, b))
    return out


def satisfies(wires, target, rows, r, gates):
    """Evaluate every clause of the formula for r gates on the assignment that the circuit `gates` gives. Returns the number
    of clauses that are false."""
    n, clauses, layout = exact.encode(wires, target, rows, r); W = len(wires)
    cols = list(wires)
    for t, a, b in gates: cols.append(apply(t, cols[a], cols[b], rows))
    true = set()
    for i, (t, a, b) in enumerate(gates):
        true.add(layout["sel"][i][(a, b)])
        for c in range(4):
            if (t >> c) & 1: true.add(layout["fn"][i][c])
    # the value variables were handed out gate by gate, row by row, after the pair and table variables
    v = max(max(layout["fn"][i]) for i in range(r))
    for i in range(r - 1):
        for row in range(1, rows):
            v += 1
            if (cols[W + i] >> row) & 1: true.add(v)
    assert v == n
    return sum(1 for c in clauses if not any((l > 0 and l in true) or (l < 0 and -l not in true) for l in c)), len(clauses)


def main(argv):
    dj, out = argv[1], argv[2]; rnd = random.Random(int(argv[argv.index("--seed") + 1]) if "--seed" in argv else 20261201)
    report = {"against_counting": [], "known_answer": [], "flipped": []}
    cols = lambda n: [sum(1 << t for t in range(1 << n) if (t >> j) & 1) for j in range(n)]
    # 1. against counting
    w3 = cols(3); b3 = smallest(w3, 8, 4)
    t3 = [f for f in range(256) if (f ^ 255 if f & 1 else f) not in {0} | {(w ^ 255 if w & 1 else w) for w in w3}]
    report["against_counting"].append(compare("every function of 3 bits that needs a gate", w3, 8, 4, t3, b3))
    w4 = cols(4); b4 = smallest(w4, 16, 4)
    flip = lambda fs, full: [f ^ full if n % 2 else f for n, f in enumerate(fs)]      # every second one as its complement: 1 on row 0
    report["against_counting"].append(compare("functions of 4 bits within 4 gates, a sample", w4, 16, 4, flip(rnd.sample(sorted(b4), 150), 65535), b4))
    far = [f for f in (rnd.getrandbits(16) for _ in range(400)) if (f ^ 65535 if f & 1 else f) not in b4 and f not in (0, 65535)][:60]
    report["against_counting"].append(compare("functions of 4 bits that need more than 4 gates, a sample", w4, 16, 4, far, b4))
    w5 = cols(5); b5 = smallest(w5, 32, 3)
    report["against_counting"].append(compare("functions of 5 bits within 3 gates, a sample", w5, 32, 3, flip(rnd.sample(sorted(b5), 100), (1 << 32) - 1), b5))
    for trial in range(4):                                                        # some gates given in advance
        pre = list(w4)
        for _ in range(2 + trial % 2):
            a, b = rnd.sample(pre, 2); pre.append(apply(rnd.choice(NONTRIVIAL), a, b, 16))
        bp = smallest(pre, 16, 3)
        report["against_counting"].append(compare("4 bits with %d gates given in advance, a sample (trial %d)" % (len(pre) - 4, trial), pre, 16, 3, flip(rnd.sample(sorted(bp), 60), 65535), bp))
    # with and without the additions, at sizes the counting above does not reach
    report["with_and_without"] = []

    trivial = lambda wires, rows, f: f in (0, (1 << rows) - 1) or any(f in (w, w ^ ((1 << rows) - 1)) for w in wires)

    def any4():
        while True:
            f = rnd.getrandbits(16)
            if not trivial(w4, 16, f): return w4, 16, f

    def given3():
        while True:
            pre = list(w4)
            for _ in range(3):
                a, b = rnd.sample(pre, 2); pre.append(apply(rnd.choice(NONTRIVIAL), a, b, 16))
            f = rnd.getrandbits(16)
            if len(set(pre)) == 7 and not trivial(pre, 16, f): return pre, 16, f
    report["with_and_without"].append(both_ways("random functions of 4 bits whose smallest size is 4 or 5", any4, (4, 5), 24, 5))
    report["with_and_without"].append(both_ways("random functions of 4 bits with 3 random gates given in advance, smallest size 3, 4 or 5", given3, (3, 4, 5), 24, 5))
    # 2 and 3. the known answers
    for d in json.load(open(dj))["decoders"]:
        for mode in ("decoder", "completion"):
            wires, target, rows, note = exact.problem(dj, d["name"], mode); W = len(wires)
            if mode == "decoder":
                pos = {w: j for j, w in enumerate(d["decoder_reads"])}; first = d["output_wire"] - 7
                gates = [(t, pos[a] if a in pos else 5 + (a - first), pos[b] if b in pos else 5 + (b - first)) for t, a, b in d["decoder_gates"]]
            else:
                gates = [tuple(g) for g in d["decoder_gates"]]
            assert exact.right(wires, target, rows, gates)
            canon = canonical(wires, rows, gates); assert exact.right(wires, target, rows, canon)
            bad, total = satisfies(wires, target, rows, 8, canon)
            assert bad == 0, (d["name"], mode, "the known circuit breaks %d clauses of the formula for 8 gates" % bad)
            report["known_answer"].append({"name": d["name"], "mode": mode, "clauses": total, "false_clauses": bad})
            flipped = target ^ (1 << rnd.randrange(1, rows)); bad2, _ = satisfies(wires, flipped, rows, 8, canon)
            assert bad2 > 0, (d["name"], mode, "a wrong table is not noticed")
            report["flipped"].append({"name": d["name"], "mode": mode, "false_clauses_with_one_row_flipped": bad2})
    json.dump(report, open(out, "w"), indent=1)
    for part in report.values():
        for row in part: print(row)


if __name__ == "__main__":
    main(sys.argv)

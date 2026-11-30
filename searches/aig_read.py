#!/usr/bin/env python3
"""aig_read.py FILE.aig

Reads a binary AIGER file (an and-inverter graph; ABC writes an XOR node as an AND whose two fanins are in the
opposite order, which shows as a second delta that wraps round 2**32) and prints what its outputs compute.
Read-only; the file is data and is never executed. Written to check, independently, a claim about one published
circuit: that it computes the majority of nine inputs with 24 two-input gates.

For each output: the inputs it depends on, whether it is a threshold function of them (and which), and the number
of nodes in its cone. With --restrict: for a majority-of-nine output, fix each input in turn to the value that
leaves "at least 4 of the other 8", fold constants, drop what nothing reads, and count the gates that are left.
A gate here is any two-input function: negations on wires are free."""
import sys

path = sys.argv[1]
data = open(path, "rb").read()
nl = data.index(b"\n"); head = data[:nl].split()
assert head[0] == b"aig", head
M, I, L, O, A = map(int, head[1:6]); assert L == 0
pos = nl + 1; outs = []
for _ in range(O):
    e = data.index(b"\n", pos); outs.append(int(data[pos:e])); pos = e + 1


def varint():
    global pos
    x = 0; sh = 0
    while True:
        b = data[pos]; pos += 1
        x |= (b & 0x7F) << sh; sh += 7
        if not b & 0x80: return x


nodes = {}          # variable -> (kind, literal a, literal b)
for i in range(A):
    lhs = 2 * (I + 1 + i)
    d0 = varint(); d1 = varint()
    r0 = (lhs - d0) & 0xFFFFFFFF; r1 = (r0 - d1) & 0xFFFFFFFF
    kind = "xor" if r1 > r0 else "and"          # ABC's convention for an XOR node
    assert r0 < lhs and r1 < lhs, (lhs, r0, r1)
    nodes[lhs // 2] = (kind, r0, r1)
if "--recover-xor" in sys.argv:
    # a plain AIG spends three AND nodes on an XOR: n = AND(not x, not y), x = AND(p, q), y = AND(not p, not q).
    # Where x and y are read by n alone, the three are one two-input gate.
    reads = {}
    for v, (k, a, b) in nodes.items():
        for l in (a, b): reads.setdefault(l >> 1, []).append(v)
    for o in outs: reads.setdefault(o >> 1, []).append("out")
    found = 0
    for v in sorted(nodes):
        k, a, b = nodes[v]
        if k != "and" or not (a & 1 and b & 1): continue
        x, y = a >> 1, b >> 1
        if x not in nodes or y not in nodes or x == y or nodes[x][0] != "and" or nodes[y][0] != "and": continue
        if reads.get(x) != [v] or reads.get(y) != [v]: continue
        xa, xb = nodes[x][1], nodes[x][2]; ya, yb = nodes[y][1], nodes[y][2]
        if {xa ^ 1, xb ^ 1} == {ya, yb}:
            nodes[v] = ("xor", xa, xb); del nodes[x]; del nodes[y]; found += 1
    print("recovered %d XOR gates from triples of AND nodes: %d two-input gates in all" % (found, len(nodes)))
N = 1 << I
FULL = (1 << N) - 1
tt = {0: 0}
for v in range(1, I + 1):                         # input v: bit number x of the table is bit (v-1) of x
    t = 0; block = 1 << (v - 1)
    pattern = ((1 << block) - 1) << block; period = 2 * block; t = 0
    for k in range(0, N, period): t |= pattern << k
    tt[v] = t
lit = lambda l: tt[l >> 1] ^ (FULL if l & 1 else 0)
for v in sorted(nodes):
    k, a, b = nodes[v]
    tt[v] = (lit(a) ^ lit(b)) if k == "xor" else (lit(a) & lit(b))
print("%s: %d inputs, %d outputs, %d nodes (%d xor, %d and)" % (path.split("/")[-1], I, O, len(nodes), sum(1 for n in nodes.values() if n[0] == "xor"), sum(1 for n in nodes.values() if n[0] == "and")))


def cone(l, acc):
    v = l >> 1
    if v in nodes and v not in acc:
        acc.add(v); cone(nodes[v][1], acc); cone(nodes[v][2], acc)
    return acc


def depends(t, v):
    block = 1 << (v - 1); m = tt[v]
    return ((t & m) >> block) != (t & ~m & FULL)


def describe(t):
    dep = [v for v in range(1, I + 1) if depends(t, v)]
    # polarity of each input: does raising it ever lower the output?
    pol = {}
    for v in dep:
        block = 1 << (v - 1); m = tt[v]; hi = (t & m) >> block; lo = t & ~m & FULL
        up = not (lo & ~hi & (FULL >> block if False else FULL)); down = not (hi & ~lo)
        pol[v] = "+" if up else "-" if down else "?"
    kind = None
    if all(p in "+-" for p in pol.values()):
        # the count of "effective" true inputs for every x, then: is the output a threshold of that count?
        by = {}
        ok = True
        for x in range(N):
            c = sum(1 for v in dep if ((x >> (v - 1)) & 1) == (1 if pol[v] == "+" else 0))
            o = (t >> x) & 1
            if by.setdefault(c, o) != o: ok = False; break
        if ok:
            ones = sorted(c for c, o in by.items() if o); zeros = sorted(c for c, o in by.items() if not o)
            if ones and zeros and min(ones) > max(zeros): kind = "at least %d of %d" % (min(ones), len(dep))
            elif ones and zeros and max(ones) < min(zeros): kind = "at most %d of %d" % (max(ones), len(dep))
            else: kind = "symmetric, true at counts %s" % ones
    return dep, pol, kind


res = []
for j, o in enumerate(outs):
    t = lit(o); dep, pol, kind = describe(t); c = cone(o, set())
    print("output %d (literal %d): depends on inputs %s polarity %s | %s | cone of %d nodes (%d xor)" % (
        j, o, dep, "".join(pol[v] for v in dep), kind, len(c), sum(1 for v in c if nodes[v][0] == "xor")))
    res.append((o, t, dep, pol, kind, c))

if "--restrict" in sys.argv:
    for o, t, dep, pol, kind, c in res:
        if kind != "at least 5 of 9": continue
        print("restricting the majority output, cone of %d gates:" % len(c))
        counts = []
        # Fixed to true, the other eight decide "at least 4 of 8". Fixed to false they decide "at least 5 of 8", and
        # that circuit with every input and the output negated (free here) decides "at least 4 of 8" too: the dual.
        for fixed, to_true in [(v, True) for v in dep] + [(v, False) for v in dep]:
            val_true = (1 if pol[fixed] == "+" else 0) ^ (0 if to_true else 1)   # the value the input is fixed to
            need = 4 if to_true else 5
            # symbolic folding: every signal is ("const", bit) or ("sig", key, negated)
            sig = {0: ("c", 0)}
            for v in range(1, I + 1): sig[v] = ("c", val_true) if v == fixed else ("s", "x%d" % v, 0)
            gates = {}                                           # key -> (kind, (key a, neg a), (key b, neg b))

            def L(l):
                s = sig[l >> 1]; n = l & 1
                return ("c", s[1] ^ n) if s[0] == "c" else ("s", s[1], s[2] ^ n)
            for v in sorted(c):
                k, a, b = nodes[v]; x, y = L(a), L(b)
                if k == "and":
                    if x[0] == "c": out = y if x[1] else ("c", 0)
                    elif y[0] == "c": out = x if y[1] else ("c", 0)
                    elif x[1] == y[1]: out = x if x[2] == y[2] else ("c", 0)
                    else: gates["g%d" % v] = ("and", x[1:], y[1:]); out = ("s", "g%d" % v, 0)
                else:
                    if x[0] == "c": out = y if not x[1] else (("c", y[1] ^ 1) if y[0] == "c" else ("s", y[1], y[2] ^ 1))
                    elif y[0] == "c": out = x if not y[1] else ("s", x[1], x[2] ^ 1)
                    elif x[1] == y[1]: out = ("c", x[2] ^ y[2])
                    else: gates["g%d" % v] = ("xor", x[1:], y[1:]); out = ("s", "g%d" % v, 0)
                sig[v] = out
            top = L(o); assert top[0] == "s", "the output folded to a constant"
            live = set(); stack = [top[1]]
            while stack:
                kk = stack.pop()
                if kk in gates and kk not in live:
                    live.add(kk); stack += [gates[kk][1][0], gates[kk][2][0]]
            # check the folded circuit on all inputs of the other eight: it must be "at least 4 of 8"
            others = [v for v in dep if v != fixed]
            good = True
            for x in range(1 << len(others)):
                val = {"x%d" % v: (x >> i) & 1 for i, v in enumerate(others)}
                for kk in sorted(live, key=lambda s: int(s[1:])):
                    kind2, (ka, na), (kb, nb) = gates[kk]
                    a_ = val[ka] ^ na; b_ = val[kb] ^ nb
                    val[kk] = (a_ ^ b_) if kind2 == "xor" else (a_ & b_)
                got = val[top[1]] ^ top[2]
                eff = sum(1 for i, v in enumerate(others) if ((x >> i) & 1) == (1 if pol[v] == "+" else 0))
                if got != (1 if eff >= need else 0): good = False; break
            counts.append((fixed, len(live), good, to_true))
            print("  input %d fixed to %s: %d gates left; at least %d of the other 8 on all 256 rows: %s" % (fixed, "true" if to_true else "false", len(live), need, good))
        print("  gate counts:", [n for _, n, _, _ in counts], "| all correct:", all(g for _, _, g, _ in counts), "| smallest:", min(n for _, n, _, _ in counts))
        if "--json" in sys.argv:
            import hashlib, json
            json.dump({"file": path.split("/")[-1], "sha256": hashlib.sha256(data).hexdigest(), "and_nodes": A, "gates": len(nodes),
                       "xor_gates": sum(1 for n in nodes.values() if n[0] == "xor"), "and_gates": sum(1 for n in nodes.values() if n[0] == "and"),
                       "output": kind, "inputs_of_output": dep, "left_after_fixing": [n for _, n, _, tt_ in counts if tt_], "left_after_fixing_to_false": [n for _, n, _, tt_ in counts if not tt_],
                       "each_is_at_least_4_of_8": all(g for _, _, g, tt_ in counts if tt_), "each_dual_is_at_least_5_of_8": all(g for _, _, g, tt_ in counts if not tt_)},
                      open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8"), indent=1)

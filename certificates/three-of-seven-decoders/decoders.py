#!/usr/bin/env python3
"""decoders.py GOAL_CLONE COMMIT OUT_JSON

Reads the two accepted answers `Proofs/thr3_7_le_17.lean` and `Proofs/ex3_7_le_16.lean` of the goal circuit-records at COMMIT
and writes, for each, the truth table of its decoder: the function of five bits that the last eight gates compute.

Both circuits have the same shape. Two groups of three inputs are each counted by a few gates into two wires, a "low" and a
"high" one, and the last eight gates read only those four wires and the seventh input. The table is derived twice, by two
routes that share nothing but the list of gates:

  from the circuit   run the circuit on all 128 inputs and note, for each, the five bits the decoder reads and the bit it gives;
  from the words     take what the answer's comment says (which inputs are in each group, how a count 0..3 is coded in two bits)
                     and compute "at least 3" or "exactly 3" of the two counts and the seventh input directly.

The script stops unless the two agree on all 32 rows, unless each of the 32 rows occurs, and unless the circuit is right on all
128 inputs. Row r of a table has  low1 = bit 0 of r, high1 = bit 1, low2 = bit 2, high2 = bit 3, seventh input = bit 4.

Standard library only."""
import hashlib, json, re, subprocess, sys

SPEC = {  # what each answer's comment says, and what the function is
    "thr3_7_le_17": {"file": "Proofs/thr3_7_le_17.lean", "words": "at least 3 of 7", "want": lambda n: n >= 3, "gates": 17,
                     "codes": ([0, 1, 2, 3], [0, 3, 1, 2]), "low_high": ([8, 11], [15, 13])},
    "ex3_7_le_16": {"file": "Proofs/ex3_7_le_16.lean", "words": "exactly 3 of 7", "want": lambda n: n == 3, "gates": 16,
                    "codes": ([0, 3, 1, 2], [0, 3, 1, 2]), "low_high": ([10, 8], [14, 12])},
}


def read_answer(text):
    """The gates ⟨table, a, b⟩ in order, the output wire, and the two lists the comment gives."""
    gates = [tuple(int(v) for v in m) for m in re.findall(r"⟨(\d+), (\d+), (\d+)⟩", text)]
    out = int(re.search(r"exact ⟨gates, (\d+),", text).group(1))
    codes = re.search(r"as two-bit integers \[([0-9, ]+)\] and \[([0-9, ]+)\], respectively", text)
    wires = re.search(r"wire indices are \[([0-9, ]+)\] and \[([0-9, ]+)\]", text)
    ints = lambda s: [int(v) for v in s.split(",")]
    return gates, out, (ints(codes.group(1)), ints(codes.group(2))), (ints(wires.group(1)), ints(wires.group(2)))


def run(gates, x):
    w = [(x >> i) & 1 for i in range(7)]
    for table, a, b in gates:
        w.append((table >> (2 * w[a] + w[b])) & 1)
    return w


def support(gates, wire):
    """The inputs that a wire depends on, found by flipping each input on every one of the 128 inputs."""
    return [i for i in range(7) if any(run(gates, x)[wire] != run(gates, x ^ (1 << i))[wire] for x in range(128))]


def one(name, text):
    S = SPEC[name]; gates, out, codes, low_high = read_answer(text)
    assert len(gates) == S["gates"] and out == 7 + len(gates) - 1, (name, len(gates), out)
    assert (codes, low_high) == (tuple(S["codes"]), tuple(S["low_high"])), (name, "the comment differs from what this script expects", codes, low_high)
    assert all(a < 7 + i and b < 7 + i for i, (t, a, b) in enumerate(gates)), "a gate reads a wire that is not there yet"
    assert all(run(gates, x)[out] == S["want"](bin(x).count("1")) for x in range(128)), (name, "the circuit is wrong on some input")
    dec = gates[-8:]; first = 7 + len(gates) - 8                       # the decoder: the last eight gates
    reads = sorted({w for t, a, b in dec for w in (a, b) if w < first})
    (l1, h1), (l2, h2) = low_high
    assert reads == sorted([l1, h1, l2, h2, 6]), (name, "the last eight gates read other wires than the comment says", reads)
    g1, g2 = support(gates, l1), support(gates, l2)
    assert support(gates, h1) == g1 and support(gates, h2) == g2 and len(g1) == len(g2) == 3 and sorted(g1 + g2) == [0, 1, 2, 3, 4, 5], (name, g1, g2)
    # route 1, from the circuit
    seen = {}
    for x in range(128):
        w = run(gates, x); row = w[l1] | w[h1] << 1 | w[l2] << 2 | w[h2] << 3 | w[6] << 4
        assert seen.setdefault(row, w[out]) == w[out], (name, "two inputs give the decoder the same five bits and different outputs", row)
        c1, c2 = sum(w[i] for i in g1), sum(w[i] for i in g2)
        assert w[l1] + 2 * w[h1] == codes[0][c1] and w[l2] + 2 * w[h2] == codes[1][c2], (name, "a count is not coded as the comment says", x)
    assert sorted(seen) == list(range(32)), (name, "some of the 32 rows never occur", len(seen))
    # route 2, from the words: decode the two codes back to counts, add the seventh input, apply the function
    inv1, inv2 = {c: n for n, c in enumerate(codes[0])}, {c: n for n, c in enumerate(codes[1])}
    assert len(inv1) == len(inv2) == 4
    words = {r: int(S["want"](inv1[r & 3] + inv2[(r >> 2) & 3] + (r >> 4))) for r in range(32)}
    assert words == seen, (name, "the two routes disagree")
    bits = "".join(str(seen[r]) for r in range(32))
    return {"name": name, "function": S["words"], "answer_file": S["file"], "answer_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "gates": [list(g) for g in gates], "output_wire": out, "group_inputs": [g1, g2], "codes": [list(c) for c in codes],
            "low_high_wires": [list(p) for p in low_high], "encoder_gates": len(gates) - 8, "decoder_gates": [list(g) for g in dec],
            "decoder_reads": [l1, h1, l2, h2, 6], "row_bits": "row r: low1 = bit 0, high1 = bit 1, low2 = bit 2, high2 = bit 3, seventh input = bit 4",
            "table": bits, "table_hex": "%08x" % int(bits[::-1], 2), "ones": bits.count("1")}


def main(argv):
    clone, commit, out = argv[1:4]
    full = subprocess.run(["git", "-C", clone, "rev-parse", commit], capture_output=True, text=True, check=True).stdout.strip()
    rows = []
    for name in SPEC:
        text = subprocess.run(["git", "-C", clone, "show", "%s:%s" % (full, SPEC[name]["file"])], capture_output=True, text=True, check=True).stdout
        rows.append(one(name, text))
    json.dump({"goal": "circuit-records", "goal_commit": full, "decoders": rows}, open(out, "w"), indent=1)
    for r in rows: print(r["name"], "| encoder gates", r["encoder_gates"], "| decoder reads", r["decoder_reads"], "| table", r["table"], "| hex", r["table_hex"], "| ones", r["ones"])


if __name__ == "__main__":
    main(sys.argv)

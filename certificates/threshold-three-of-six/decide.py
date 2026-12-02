#!/usr/bin/env python3
"""decide.py LIST_JSON FAMILY N R C STATE_JSON [--workers W]

Tries every two-gate splice of every circuit in LIST_JSON for the function (N, R) of FAMILY, the new input being fixed
to C in the list's function. It remembers in STATE_JSON which shapes of the list it has already tried, so it can be run
again each time the list has grown, and only the new shapes are tried. W processes side by side.

The list is for N-1 inputs: what fixing the new input to C leaves of (N, R). For the families "thr" and "mod3" that
is R - C (modulo 3 in the second); for "sym", where R is the list of values as bits, it is R shifted down by one
for C = 1 and R without its top bit for C = 0. The list's own header is checked against it.

STATE_JSON holds: the shapes tried, the number of splices tried, every circuit found (evaluated on every input when
found and again when the file is read), and whether the list was complete and certified the last time. A final line
says what the state proves: a circuit found is a circuit; "none" is a proof only when the list is complete, its
function needs exactly that many gates, and the function asked needs at least two more (see sym.py)."""
import json, os, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import splice  # noqa: E402

argv = sys.argv; opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
lst, family, n, r, c, state_file = argv[1], argv[2], int(argv[3]), int(argv[4]), int(argv[5]), argv[6]
splice.FAMILY = family


def one(d):
    """Every splice of the circuit d AND of its twins: the circuits that are d on the list's inputs and differ in a table
    entry those inputs never reach (splice.twins). The list holds one circuit of each such family."""
    splice.FAMILY = family; found = []; tried = 0; circuits = 0
    for tw in splice.twins(n - 1, [tuple(g) for g in d]):
        circuits += 1; splice.extensions.tried = 0
        for e in splice.extensions(n, tw, r, c):
            gates, o = splice.build(n, tw, e, c); assert len(gates) == len(tw) + 2 and splice.wires_of(n, gates)[o] == splice.target_mask(n, r)
            found.append(([list(g) for g in gates], o))
        tried += splice.extensions.tried
    return tried, found, circuits


if __name__ == "__main__":
    O = json.load(open(lst)); t0 = time.time()
    lower_r = {"thr": r - c, "mod3": (r - c) % 3, "sym": (r >> 1) if c else (r & ((1 << n) - 1))}[family]; assert O.get("family", "mod3") == family and O["n"] == n - 1 and O["r"] == lower_r, "the list is not for what fixing the new input leaves"
    S = json.load(open(state_file)) if os.path.exists(state_file) else {"family": family, "n": n, "r": r, "c": c, "gates": O["gates"] + 2, "tried_keys": [], "splices": 0, "circuits": 0, "found": []}
    assert (S["family"], S["n"], S["r"], S["c"], S["gates"]) == (family, n, r, c, O["gates"] + 2)
    for f in S["found"]: assert splice.wires_of(n, [tuple(g) for g in f["circuit"]])[f["out"]] == splice.target_mask(n, r)
    done = set(S["tried_keys"]); todo = [(k, cir) for k, cir in zip(O["shape_keys_in_order"], O["circuits"]) if k not in done] if "shape_keys_in_order" in O else None
    if todo is None:
        keys = [repr(splice.canonical(n - 1, [tuple(g) for g in cir])) for cir in O["circuits"]]; todo = [(k, cir) for k, cir in zip(keys, O["circuits"]) if k not in done]
    with Pool(int(opt("--workers", "3"))) as pool:
        for (k, cir), (tried, found, circuits) in zip(todo, pool.imap(one, [cir for _, cir in todo], chunksize=4)):
            S["tried_keys"].append(k); S["splices"] += tried; S["circuits"] += circuits
            for gates, o in found:
                key = repr(splice.canonical_exact(n, [tuple(g) for g in gates], o))
                if key not in {f["shape"] for f in S["found"]}: S["found"].append({"shape": key, "circuit": gates, "out": o})
    S["list_complete"] = bool(O["complete"]); S["list_certified"] = bool(O.get("certified")); S["list_shapes"] = len(O["circuits"]); S["list_parts"] = [O.get("parts"), O.get("parts_wanted")]
    json.dump(S, open(state_file + ".tmp", "w")); os.replace(state_file + ".tmp", state_file)
    all_tried = len(set(S["tried_keys"])) >= len(O["circuits"])
    print("(%d, %d) of %s in %d gates, new input fixed to %d: %d new shapes tried now, %d of the list's %d in all, %s circuits with their twins, %s splices; FOUND %d circuit(s); list %s; %.0f s" % (
        n, r, family, S["gates"], c, len(todo), len(set(S["tried_keys"])), len(O["circuits"]), format(S["circuits"], ","), format(S["splices"], ","), len(S["found"]),
        ("COMPLETE%s: %s" % (" and certified" if S["list_certified"] else "", "every circuit of this size is found here" if all_tried else "not all tried yet")) if O["complete"] else "not complete yet (parts %s of %s)" % tuple(S["list_parts"]),
        time.time() - t0))

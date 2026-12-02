#!/usr/bin/env python3
"""random_search_test.py SEEDS WORKERS      (first: cc -O2 -o evolve5 evolve5.c, in this directory)

Do circuits of 10 gates for "at least 2 of 5" that a RANDOM search finds, with no solver, all appear among the circuits
that the splices were tried on? Those are the circuits of list_at_least_2_of_5.json and their twins (splice.twins):
circuits that differ from a listed one only in a table entry no input reaches. A circuit found that is not among them
would show that the search for a 12-gate circuit left some smallest circuit out.

Each circuit found is evaluated on every input and looked up by an exact description that includes its tables
(splice.canonical_exact). The test also counts the circuits found whose class of wire functions is in the list while
the circuit itself is only among the twins: before the twins were added, those were circuits never spliced.
Writes random_search_test.json."""
import json, os, re, subprocess, sys, time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.environ["SPLICE_FAMILY"] = "thr"
import splice  # noqa: E402
splice.FAMILY = "thr"


def one(seed):
    out = subprocess.run([os.path.join(HERE, "evolve5"), "5", "0", "2", "10", "6", str(seed)], capture_output=True, text=True).stdout
    m = re.search(r"FOUND (\d+) gates: (\[.*\]) read at wire (\d+)", out)
    if not m: return seed, None
    gates = [tuple(g) for g in json.loads(m.group(2))]; o = int(m.group(3))
    assert splice.wires_of(5, gates)[o] == splice.target_mask(5, 2), "a found circuit is wrong"
    return seed, (len(gates), o, repr(splice.canonical_exact(5, gates, o)), [list(g) for g in gates])


def keys_of(cir):
    tw = list(splice.twins(5, [tuple(g) for g in cir]))
    return [repr(splice.canonical_exact(5, g)) for g in tw]


if __name__ == "__main__":
    seeds, workers = int(sys.argv[1]), int(sys.argv[2]); t0 = time.time()
    L = json.load(open(os.path.join(HERE, "list_at_least_2_of_5.json"))); assert L["complete"] and L["certified"] and (L["family"], L["n"], L["r"], L["gates"]) == ("thr", 5, 2, 10)
    listed, twin_only = set(), set()
    with Pool(workers) as pool:
        for ks in pool.imap(keys_of, L["circuits"], chunksize=64):
            assert ks[0] not in listed and ks[0] not in twin_only, "a circuit of the list is the twin of another"
            listed.add(ks[0])
            for k in ks[1:]: assert k not in listed and k not in twin_only, "two twins have one description"; twin_only.add(k)
        assert len(listed) == L["shapes"]
        found = 0; sizes = {}; hit_listed, hit_twin = set(), set(); n_twin = 0; misses = []
        for seed, r in pool.imap_unordered(one, range(1, seeds + 1), chunksize=4):
            if r is None: continue
            n, o, key, gates = r; found += 1; sizes[str(n)] = sizes.get(str(n), 0) + 1
            if n != 10 or o != 14: misses.append({"seed": seed, "why": "not 10 gates read at the last", "gates": gates, "out": o}); continue
            if key in listed: hit_listed.add(key)
            elif key in twin_only: hit_twin.add(key); n_twin += 1
            else: misses.append({"seed": seed, "why": "NOT AMONG THE CIRCUITS THAT WERE SPLICED", "gates": gates, "out": o})
    res = {"seeds": seeds, "found": found, "sizes": sizes, "list_circuits": len(listed), "twins_beside_the_list": len(twin_only), "circuits_spliced": len(listed) + len(twin_only),
           "found_that_are_twins_only": n_twin, "distinct_circuits_hit": len(hit_listed) + len(hit_twin), "misses": misses, "seconds": round(time.time() - t0)}
    json.dump(res, open(os.path.join(HERE, "random_search_test.json"), "w"), indent=1)
    print({k: (v if k != "misses" else len(v)) for k, v in res.items()})

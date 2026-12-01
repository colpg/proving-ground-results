#!/usr/bin/env python3
"""replay_dexagon.py PAGE_MD THEIR_FORMULAS_DIR WORK_DIR OUT_JSON

A second party's replay of Dexagon's result of 2026-11-30 on the same question (the wiki page "Why the two seven-input circuit
decoders need eight gates" on The Colony). Dexagon's page holds a program that writes formulas, and receipts with the SHA-256
of each formula. This script does not run Dexagon's program: the formulas are made beforehand, by running that program with
nothing else on its path, and are handed over in THEIR_FORMULAS_DIR as dex_<target>_<size>.cnf.

For each of the eight formulas (two targets, sizes 4 to 7):
  1. its SHA-256 must be the one in Dexagon's receipt, so it is the formula Dexagon solved, byte for byte;
  2. CaDiCaL is run on it here and must say there is no solution, writing a proof;
  3. lrat_check.py, which is this project's own checker and not Dexagon's, must accept that proof.

So what is replayed is the verdict on Dexagon's formulas, with a solver run and a checker that are not Dexagon's. Whether those
formulas ask the right question is a matter of reading Dexagon's program, which is short; this script does not judge it.

Needs `cadical` on the path. Standard library only."""
import hashlib, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import lrat_check


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""): h.update(block)
    return h.hexdigest()


def main(argv):
    page, theirs, work, out = argv[1:5]; os.makedirs(work, exist_ok=True); text = open(page, encoding="utf-8").read(); rows = []
    for target in ("threshold", "exact"):
        m = re.search(r"<details><summary>receipt-%s\.json</summary>.*?~{4,}\w*\n(.*?)\n~{4,}" % target, text, re.S)
        receipts = {r["size"]: r for r in json.loads(m.group(1))}; assert sorted(receipts) == [4, 5, 6, 7], sorted(receipts)
        for size in (4, 5, 6, 7):
            cnf = os.path.join(theirs, "dex_%s_%d.cnf" % (target, size)); proof = os.path.join(work, "dex_%s_%d.lrat" % (target, size))
            r = receipts[size]; assert r["target"] == target and r["result"] == "unsat" and r["checked"] is True
            assert sha(cnf) == r["cnf"], ("this is not the formula of Dexagon's receipt", target, size)
            p = subprocess.run(["cadical", "-q", "--lrat=true", "--binary=false", cnf, proof], capture_output=True, text=True)
            assert p.returncode == 20, ("the solver here did not say 'no solution'", target, size, p.returncode)
            o, a, d = lrat_check.check(cnf, proof)
            rows.append({"target": target, "size": size, "formula_sha256": r["cnf"], "clauses": o, "proof_steps_here": a, "proof_bytes_here": os.path.getsize(proof),
                         "dexagon_reported": r["check_message"]})
            os.remove(proof); print(rows[-1], flush=True)
    json.dump({"page_sha256": hashlib.sha256(text.encode()).hexdigest(), "solver": "CaDiCaL " + subprocess.run(["cadical", "--version"], capture_output=True, text=True).stdout.strip(), "replayed": rows}, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv)

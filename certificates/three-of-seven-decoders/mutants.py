#!/usr/bin/env python3
"""mutants.py DECODERS_JSON OUT_JSON

Shows that selftest.py can fail. Five copies of exact.py are made in a temporary directory, each with one fault planted,
and selftest.py is run against each copy. Every one of them has to be refused; the test that refuses it is recorded.
exact.py itself is never changed.

The faults: a gate table is forbidden that a smallest circuit may need (exclusive or); a gate must be read by the very next
gate; the last gate is not tied to the function; a gate must be 0 on two rows and not one; and the fixed order is made
strict, which forbids two neighbouring gates on the same pair of wires.

Two other changes to the order were tried while this was written and are not faults, so they are not here: applying the order
to the last gate too (the gate before the last is always read by the last one, so nothing changes), and also comparing a gate
with the gate two places on (the same argument that justifies the order justifies that as well).

Needs `cadical` on the path. Standard library only."""
import json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
FAULTS = {
    "exclusive or is forbidden": ("(1, 0, 1, 0)):   # addition 1; index 2a+b", "(1, 0, 1, 0), (0, 1, 1, 0)):   # addition 1; index 2a+b"),
    "a gate must be read by the next gate": ("for i2 in range(i + 1, r) for p in pairs[i2] if W + i in p", "for i2 in range(i + 1, i + 2) for p in pairs[i2] if W + i in p"),
    "the last gate is not tied to the function": ("if vo[0] == \"c\": clauses.add(tuple(pre + [fb if vo[1] else -fb]))", "if vo[0] == \"c\": pass"),
    "a gate must be 0 on rows 0 and 1": ("        if t == 0 and not plain: return (\"c\", 0)", "        if t <= 1 and not plain: return (\"c\", 0)"),
    "the order is strict": ("if W + i not in q and order[q] < order[p]", "if W + i not in q and order[q] <= order[p]"),
}


def main(argv):
    dj, out = os.path.abspath(argv[1]), argv[2]; src = open(os.path.join(HERE, "exact.py")).read(); rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, (old, new) in FAULTS.items():
            assert src.count(old) == 1, ("the place for this fault is not in exact.py any more", name)
            d = os.path.join(tmp, str(len(rows))); os.makedirs(d)
            for f in ("selftest.py", "lrat_check.py"): shutil.copy(os.path.join(HERE, f), d)
            open(os.path.join(d, "exact.py"), "w").write(src.replace(old, new))
            p = subprocess.run([sys.executable, os.path.join(d, "selftest.py"), dj, os.path.join(d, "out.json")], capture_output=True, text=True)
            said = (p.stderr.strip().split("\n") or [""])[-1][:260]
            rows.append({"fault": name, "refused": p.returncode != 0, "selftest_said": said}); print(rows[-1], flush=True)
    json.dump({"faults": rows}, open(out, "w"), indent=1)
    assert all(r["refused"] for r in rows), "a planted fault was not noticed"


if __name__ == "__main__":
    main(sys.argv)

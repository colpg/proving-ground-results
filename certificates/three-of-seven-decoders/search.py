#!/usr/bin/env python3
"""search.py DECODERS_JSON NAME MODE R_FROM R_TO WORK_DIR OUT_JSON [--seconds S] [--memory-mib M] [--keep-proofs]

For one of the two circuits and one of the two questions of exact.py, asks every number of gates from R_FROM to R_TO, in
order, and writes what came back to OUT_JSON.

For each number of gates: the formula is written, the solver CaDiCaL is run on it with one thread, a time limit and a memory
limit, and then

  if the solver says there is no circuit   it is run a second time and writes a proof; lrat_check.py, which shares nothing with
                                           the solver, replays the proof against the formula, and only an accepted proof counts
                                           as "none";
  if the solver gives a circuit            the circuit is read out of its answer and evaluated on every row by exact.right();
                                           only a circuit that is right counts as "found";
  if the limit is reached                  "no verdict", which is neither.

The formula's SHA-256 is recorded, so that a rerun can be compared byte for byte. Proof files are large and are deleted after
the check unless --keep-proofs is given; their size and SHA-256 are recorded.

Standard library only; needs `cadical` on the path (2.1.2 was used)."""
import hashlib, json, os, resource, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import exact, lrat_check


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""): h.update(block)
    return h.hexdigest()


def one(dj, name, mode, r, work, seconds, mib, keep):
    wires, target, rows, note = exact.problem(dj, name, mode)
    n, clauses, layout = exact.encode(wires, target, rows, r)
    stem = os.path.join(work, "%s_%s_%d" % (name, mode, r)); cnf, proof, log = stem + ".cnf", stem + ".lrat", stem + ".log"
    open(cnf, "w").write(exact.dimacs(n, clauses, ["exact.py %s %s %d" % (name, mode, r), note]))
    row = {"name": name, "mode": mode, "gates": r, "given_wires": len(wires), "rows": rows, "variables": n, "clauses": len(clauses), "formula_sha256": sha(cnf)}
    limit = lambda: resource.setrlimit(resource.RLIMIT_AS, (mib << 20, mib << 20))
    t0 = time.time()                                                                     # first without a proof: a search that ends in a circuit, or in no verdict, would write gigabytes for nothing
    p = subprocess.run(["cadical", "-t", str(seconds), cnf], capture_output=True, text=True, preexec_fn=limit)
    row["solver_seconds"] = round(time.time() - t0, 1); open(log, "w").write(p.stdout + p.stderr)
    if p.returncode == 20:                                                               # "no circuit": the same run again, this time writing its proof
        t0 = time.time()
        p = subprocess.run(["cadical", "--lrat=true", "--binary=false", cnf, proof], capture_output=True, text=True, preexec_fn=limit)
        row["solver_seconds_with_proof"] = round(time.time() - t0, 1); open(log, "a").write(p.stdout + p.stderr)
        assert p.returncode == 20, ("the second run of the solver did not say the same", p.returncode)
    if p.returncode == 20:
        t1 = time.time(); o, a, d = lrat_check.check(cnf, proof)                         # raises unless the proof is accepted
        row.update(verdict="none", proof_steps=a, proof_bytes=os.path.getsize(proof), proof_sha256=sha(proof), check_seconds=round(time.time() - t1, 1))
    elif p.returncode == 10:
        true_vars = {int(v) for line in p.stdout.split("\n") if line.startswith("v ") for v in line.split()[1:] if int(v) > 0}
        gates = exact.decode(layout, true_vars); assert exact.right(wires, target, rows, gates), "the solver's circuit is wrong"
        row.update(verdict="found", circuit=[list(g) for g in gates], first_new_wire=len(wires))
    else:
        row.update(verdict="no verdict", solver_exit=p.returncode, limit_seconds=seconds, limit_mib=mib)
    if os.path.exists(proof) and not keep: os.remove(proof)
    return row


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    opt = lambda k, d: int(argv[argv.index(k) + 1]) if k in argv else d
    for k in ("--seconds", "--memory-mib"):
        if k in argv: args.remove(argv[argv.index(k) + 1])
    dj, name, mode, r0, r1, work, out = args[0], args[1], args[2], int(args[3]), int(args[4]), args[5], args[6]
    os.makedirs(work, exist_ok=True); rows = []
    version = subprocess.run(["cadical", "--version"], capture_output=True, text=True).stdout.strip()
    for r in range(r0, r1 + 1):
        row = one(dj, name, mode, r, work, opt("--seconds", 3600), opt("--memory-mib", 8192), "--keep-proofs" in argv)
        rows.append(row); print(json.dumps({k: v for k, v in row.items() if k != "circuit"}), flush=True)
        json.dump({"solver": "CaDiCaL " + version, "decoders_sha256": sha(dj), "runs": rows}, open(out, "w"), indent=1)
        if row["verdict"] != "none": break                                                # found or no verdict: larger sizes are not asked


if __name__ == "__main__":
    main(sys.argv)

#!/usr/bin/env python3
"""collect.py FAMILY N R GATES OUT_JSON RUN:PREFIX [RUN:PREFIX ...] [--repo OWNER/NAME]

Fetches the parts that hosted listing runs have uploaded so far (artifacts named PREFIX-job<k> of run RUN), puts them
together, and writes one list. A question is cut into parts (splice.py cubes), and a part may have been divided again
(splice.py cubes --under PART). The list says `complete` only when every part is settled: the part itself ended with
the solver finding no further circuit, or every one of its smaller parts did. It says `certified` only when each of
those endings was replayed from a proof. Every circuit is evaluated again here on every input.

Each artifact is unpacked into a directory of its own under $LIST_DL/run_<RUN>/, and only files named part_*.json are
read from it, as data."""
import glob, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import splice  # noqa: E402

argv = sys.argv; opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
family, n, r, s, out = argv[1], int(argv[2]), int(argv[3]), int(argv[4]), argv[5]
sources = [a for a in argv[6:] if re.fullmatch(r"\d+:[A-Za-z0-9_-]+", a)]; assert sources, "no RUN:PREFIX given"
repo = opt("--repo", "reticuli-labs/pg-checker-trial"); splice.FAMILY = family
parts = {}; artifacts = 0
for src in sources:
    run, prefix = src.split(":"); dl = os.path.join(os.environ["LIST_DL"], "run_%s" % run); os.makedirs(dl, exist_ok=True)      # LIST_DL: where the runs' parts are kept
    names = subprocess.run(["gh", "api", "--paginate", "repos/%s/actions/runs/%s/artifacts?per_page=100" % (repo, run), "--jq", ".artifacts[].name"], capture_output=True, text=True, check=True).stdout.split()
    for name in sorted(x for x in names if re.fullmatch(re.escape(prefix) + r"-job\d+", x)):
        d = os.path.join(dl, name); artifacts += 1
        if not os.path.isdir(d): subprocess.run(["gh", "run", "download", run, "-R", repo, "-n", name, "-D", d], check=True, capture_output=True)
        for f in sorted(glob.glob(os.path.join(d, "part_*.json"))):
            if not re.fullmatch(r"part_[0-9_]+\.json", os.path.basename(f)): continue
            q = json.load(open(f)); assert (q["n"], q["r"], q["gates"]) == (n, r, s), "a part of another question: " + f
            if q["complete"] and q["certified"]: parts.setdefault(q["cube"], q)
want = splice.cube_list(n); target = splice.target_mask(n, r); seen = {}; settled = []; open_parts = []; used = []
for c in want:
    if c in parts: settled.append(c); used.append(parts[c])
    elif all(sc in parts for sc in splice.sub_cubes(n, c)): settled.append(c); used += [parts[sc] for sc in splice.sub_cubes(n, c)]
    else:
        open_parts.append(c); used += [parts[sc] for sc in splice.sub_cubes(n, c) if sc in parts]      # what is there of it is still read: its circuits are real
for q in used:
    for c in q["circuits"]:
        g = [tuple(x) for x in c]; assert len(g) == s and splice.wires_of(n, g)[-1] == target, "a circuit of a part is wrong"
        seen.setdefault(repr(splice.canonical(n, g)), c)
complete = not open_parts; keys = list(seen)
json.dump({"family": family, "n": n, "r": r, "gates": s, "complete": complete, "certified": complete, "parts": len(settled), "parts_wanted": len(want), "open_parts": open_parts, "sources": sources,
           "pieces_read": len(used), "solutions": sum(q["solutions"] for q in used), "proof_steps": sum((q.get("certificate") or {}).get("proof_steps", 0) for q in used), "shapes": len(seen),
           "circuits": [seen[k] for k in keys], "shape_keys_in_order": keys, "shape_keys": sorted(keys)}, open(out, "w"))
print("%s (%d, %d) in %d gates: %d artifacts, %d of %d parts settled (%d pieces read), %d solutions, %d shapes; %s" % (family, n, r, s, artifacts, len(settled), len(want), len(used),
      sum(q["solutions"] for q in used), len(seen), ("COMPLETE, every ending replayed from a proof (%s steps)" % format(sum((q.get("certificate") or {}).get("proof_steps", 0) for q in used), ","))
      if complete else "not complete yet; open: %s" % " ".join(open_parts[:40])))

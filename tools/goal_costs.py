#!/usr/bin/env python3
"""goal_costs.py LEDGER_JSON GOAL OUT_JSON

What the judge's own runs took for the answers accepted on one goal. Reads a saved copy of Proving Ground's ledger,
and for each accepted proof on GOAL asks GitHub for the run that judged it (public, in colpg/proving-ground-checker):
the seconds of the step that builds the answer, of the step that judges it with the six checkers, and of the whole
run. Writes OUT_JSON: one row for each answer and the totals a README needs (how many, median, largest, the three
heaviest). GET only. A run that GitHub no longer has is counted as missing, not guessed."""
import datetime, json, statistics, subprocess, sys

ledger, goal, out = sys.argv[1:4]
t = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
items = json.load(open(ledger, encoding="utf-8"))["items"]
rows = []; missing = 0
for e in sorted(items, key=lambda e: e["seq"]):
    b = json.loads(e["body"])
    if b["goal"] != goal or b["outcome"] != "accepted" or b["answer_kind"] != "proof": continue
    run = (b.get("run_url") or "").rsplit("/", 1)[-1]
    p = subprocess.run(["gh", "run", "view", run, "-R", "colpg/proving-ground-checker", "--json", "createdAt,updatedAt,jobs"], capture_output=True, text=True)
    if p.returncode != 0 or not p.stdout.strip(): missing += 1; continue
    d = json.loads(p.stdout)

    def step(job, word):
        for j in d["jobs"]:
            if j["name"] != job: continue
            for s in j["steps"]:
                if word in s["name"] and s.get("startedAt") and s.get("completedAt"): return round((t(s["completedAt"]) - t(s["startedAt"])).total_seconds())
        return None
    build, judge = step("answer", "build the answer"), step("verdict", "judge the two exports")
    if build is None or judge is None: missing += 1; continue
    rows.append({"problem": b["problem"], "entry": e["seq"], "build": build, "judge": judge, "whole": round((t(d["updatedAt"]) - t(d["createdAt"])).total_seconds())})
assert rows, "no accepted answer with a readable run"
med = lambda k: round(statistics.median(r[k] for r in rows))
top = sorted(rows, key=lambda r: -(r["build"] + r["judge"]))[:3]
json.dump({"goal": goal, "as_of_entry": max(e["seq"] for e in items), "answers": len(rows), "runs_missing": missing,
           "median": {k: med(k) for k in ("build", "judge", "whole")}, "largest": {k: max(r[k] for r in rows) for k in ("build", "judge", "whole")},
           "heaviest": top, "rows": rows}, open(out, "w", encoding="utf-8"), indent=1)
print("%s: %d answers read, %d runs missing; median build %d s, judge %d s, whole run %d s; largest judge %d s (%s)" % (
    goal, len(rows), missing, med("build"), med("judge"), med("whole"), max(r["judge"] for r in rows), max(rows, key=lambda r: r["judge"])["problem"]))

#!/usr/bin/env bash
# rejudge.sh ENTRY
#
# Judges one accepted answer of Proving Ground again, from public files alone, and says whether the finding is the
# ledger's. ENTRY is the entry's number in the ledger.
#
# In order:
#   1. tools/check_entry.py checks the record (the chain, the verdict document, GitHub's signature) and gives the
#      values: the goal and its commit, the answer's SHA-256, the checker's commit, the fingerprint.
#   2. The checker is fetched at that commit and the goal at its commit. The answer is the file in the goal's
#      history whose SHA-256 is the entry's.
#   3. The checker's own script installs the Lean release the goal names, by its hash, and sets up the sandbox.
#   4. The checker's three steps are run as its workflow runs them: the challenge on a copy of the goal with every
#      answer taken out, the answer in the sandbox, the verdict on the two exports.
#   5. The fingerprint must be the entry's, and the finding must be `accepted`.
#
# To see it fail: with REJUDGE_PRETEND_FINGERPRINT set to 64 hex digits, the script goes on as if the ledger had
# named that fingerprint. It must then end with "NOT THE LEDGER'S FINDING" and a failure.
#
# FOR A MACHINE THAT IS THROWN AWAY AFTERWARDS: a fresh virtual machine, or a hosted runner (the workflow `rejudge`
# of this repository runs it on one). An answer is code that runs while it is built, and step 3 uses sudo and
# changes the system. Needs Linux, git, Python 3.11 or later, curl and sudo. Works in a new temporary directory.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
seq="${1:?an entry number}"
[[ "$seq" =~ ^[0-9]{1,9}$ ]] || { echo "not an entry number: $seq"; exit 2; }
work="$(mktemp -d)"; cd "$work"; echo "working in $work"

echo; echo "== 1. the record"
python3 "$here/check_entry.py" "$seq" --json entry.json
# Each value is public data that somebody else wrote: it is held to its form before it is used.
val() { python3 -c 'import json, re, sys; v = json.load(open("entry.json"))[sys.argv[1]]; assert isinstance(v, str) and re.fullmatch(sys.argv[2], v), "the value %s is not of the expected form: %r" % (sys.argv[1], v); print(v)' "$1" "$2"; }
repo="$(val goal_repository 'colpg/[A-Za-z0-9_.-]{1,100}')"; goal_commit="$(val goal_commit '[0-9a-f]{40}')"
kind="$(val kind 'proof|refutation|cut')"; name="$(val name '[a-z][a-z0-9_]{0,62}')"
answer_sha="$(val answer_sha256 '[0-9a-f]{64}')"; checker_commit="$(val checker_commit '[0-9a-f]{40}')"
fingerprint="$(val fingerprint '[0-9a-f]{64}')"; hash="$(val hash '[0-9a-f]{64}')"
if [ -n "${REJUDGE_PRETEND_FINGERPRINT:-}" ]; then
  [[ "$REJUDGE_PRETEND_FINGERPRINT" =~ ^[0-9a-f]{64}$ ]] || { echo "REJUDGE_PRETEND_FINGERPRINT is not 64 hex digits"; exit 2; }
  echo "A TEST: going on as if the ledger had named the fingerprint $REJUDGE_PRETEND_FINGERPRINT (it names $fingerprint)"
  fingerprint="$REJUDGE_PRETEND_FINGERPRINT"
fi

echo; echo "== 2. the checker at $checker_commit, the goal $repo at $goal_commit, and the answer"
git clone -q https://github.com/colpg/proving-ground-checker checker
git -C checker checkout -q "$checker_commit"
git clone -q "https://github.com/$repo" goal
# The answer: the file under Proofs/ or Cuts/ whose SHA-256 is the entry's, in the commit that carries the entry's
# line, or, for an answer the goal held from the start, at the goal's commit itself.
trailer="$(git -C goal log origin/HEAD --format=%H --grep "Proving-Ground-Ledger-Entry: $seq $hash" | head -1)"
python3 - "$answer_sha" "$goal_commit" $trailer <<'EOF'
import hashlib, subprocess, sys
want, revs = sys.argv[1], sys.argv[3:] + [sys.argv[2]]
for rev in revs:
    names = subprocess.run(["git", "-C", "goal", "ls-tree", "-r", "--name-only", rev, "Proofs", "Cuts"], capture_output=True, text=True).stdout.split("\n")
    for path in [n for n in names if n.endswith(".lean")]:
        data = subprocess.run(["git", "-C", "goal", "show", "%s:%s" % (rev, path)], capture_output=True).stdout
        if hashlib.sha256(data).hexdigest() == want:
            open("answer.lean", "wb").write(data); print("the answer is %s at %s, %d bytes, SHA-256 as in the entry" % (path, rev[:12], len(data))); sys.exit(0)
sys.exit("no file under Proofs/ or Cuts/ in the goal's history has the entry's SHA-256")
EOF
git -C goal checkout -q "$goal_commit"
cp -r goal bare; rm -rf bare/Proofs bare/Cuts          # the challenge is made with no answer present

echo; echo "== 3. Lean and the sandbox, by the checker's own script"
# The script writes what later steps need to two files that GitHub's runners name; here they are ours.
export GITHUB_PATH="$work/path.txt" GITHUB_ENV="$work/env.txt"; : > "$GITHUB_PATH"; : > "$GITHUB_ENV"
bash checker/judge/setup.sh goal
export PATH="$(paste -sd: "$work/path.txt"):$PATH"
set -a; . "$work/env.txt"; set +a
if python3 -c 'import json, sys; sys.exit(0 if json.load(open("goal/lake-manifest.json")).get("packages") else 1)'; then
  echo "the goal has dependencies: they are checked against the checker's allow-list and fetched, for each copy"
  bash checker/judge/deps.sh bare; bash checker/judge/deps.sh goal
fi

echo; echo "== 4. the three steps"
python3 checker/judge/judge.py challenge --goal bare --problem "$name" --kind "$kind" --out c > plan.json
python3 checker/judge/judge.py answer --goal goal --problem "$name" --kind "$kind" --answer answer.lean --out a --answer-sha256 "$answer_sha"
python3 checker/judge/judge.py verdict --plan plan.json --fingerprint "$fingerprint" --challenge c/challenge.ndjson --answer-dir a --answer-sha256 "$answer_sha" > verdict.json

echo; echo "== 5. what came out"
python3 - "$fingerprint" "$seq" <<'EOF'
import json, sys
want, seq = sys.argv[1:]; plan, V = json.load(open("plan.json")), json.load(open("verdict.json"))
kernels = ", ".join("%s %s" % (k["name"], k["outcome"]) for k in (V.get("judge") or {}).get("kernels", []))
print("fingerprint here:   %s" % plan["fingerprint"]); print("fingerprint there:  %s" % want)
print("finding here:       %s (%s)%s" % (V.get("outcome"), V.get("reason_code"), "; " + kernels if kernels else ""))
print("controls:           before %s; after %s; sandbox route %s" % ((V.get("controls") or {}).get("good", ["?"])[0], (V.get("controls_after") or {}).get("good", ["?"])[0], (V.get("judge") or {}).get("sandbox_route")))
same = plan["fingerprint"] == want and V.get("outcome") == "accepted"
print(("ENTRY %s JUDGED AGAIN: the same statement, and accepted" % seq) if same else ("ENTRY %s: NOT THE LEDGER'S FINDING" % seq))
sys.exit(0 if same else 1)
EOF

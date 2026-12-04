#!/usr/bin/env python3
"""check_entry.py SEQ [--json FILE]
check_entry.py GOAL PROBLEM [--json FILE]

Checks one accepted entry of the Proving Ground ledger from outside, with no account and Python's standard library
only. It reads The Colony's public routes and GitHub's published keys, and changes nothing.

In order:
  1. THE CHAIN. The entry's day is read from the daily exports, and every hash of that day is recomputed:
     an entry's hash is the SHA-256 of the previous entry's hash followed by its body.
  2. THE VERDICT DOCUMENT. The checker's verdict.json for the entry is fetched and its SHA-256 taken.
  3. THE TOKEN. The entry's body carries the token GitHub signed for the job that wrote that document. Its
     signature is checked against GitHub's own published key if GitHub still publishes it, and otherwise
     against the copy The Colony kept; the script says which. Then what the token names is compared with the
     entry: the document's hash (its audience), the checker's repository, its workflow file and commit, the
     run, and that the job ran on a machine of GitHub's own.
  4. THE DOCUMENT AGAINST THE ENTRY. Outcome, problem, answer and goal commit must be the entry's.
It then prints what is needed to judge the answer again on a machine of your own.

SEQ is the entry's number in the ledger. With GOAL and PROBLEM (`symmetric-circuits all_equal_low`) the whole ledger is
read for the accepted entries of that problem, they are listed, and the newest proof or refutation among them is
the one checked. An entry's number is also in the goal's repository: the commit that added the answer ends with the
line `Proving-Ground-Ledger-Entry: <seq> <hash>`.

With --json FILE the values needed to judge the answer again are also written to FILE, for a program to read
(tools/rejudge.sh does)."""
import base64, hashlib, hmac, json, sys, urllib.request

BASE = "https://thecolony.ai/api/v1/proving-ground"
GITHUB = "https://token.actions.githubusercontent.com"
unb64 = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
sha = lambda b: hashlib.sha256(b).hexdigest()


def get(url):
    req = urllib.request.Request(url if url.startswith("https://") else BASE + url, headers={"User-Agent": "proving-ground-entry-check"})
    with urllib.request.urlopen(req, timeout=60) as r: return r.read()


def stop(why): sys.exit("NOT AS IT MUST BE: " + why)


OUT = None
if "--json" in sys.argv:
    at = sys.argv.index("--json"); OUT = sys.argv[at + 1]; del sys.argv[at:at + 2]
days = sorted(json.loads(get("/ledger/exports?limit=500"))["items"], key=lambda d: d["day"])
if len(sys.argv) == 3:
    goal, problem = sys.argv[1:]; mine = []
    for d in days:
        for line in get("/ledger/export/%s" % d["day"]).decode("utf-8").splitlines():
            e = json.loads(line); x = json.loads(e["body"])
            if x.get("goal") == goal and x.get("problem") == problem and x.get("outcome") == "accepted": mine.append((e["seq"], x["answer_kind"], d["day"]))
    for m in mine: print("   entry %d: %s, accepted, %s" % m)
    proofs = [m for m in mine if m[1] in ("proof", "refutation")]
    if not proofs: stop("the ledger has no accepted proof or refutation of %s in %s%s" % (problem, goal, " (the entries above are of other kinds: give one by its number)" if mine else ""))
    seq = proofs[-1][0]
elif len(sys.argv) == 2 and sys.argv[1].isdigit(): seq = int(sys.argv[1])
else: sys.exit(__doc__.split("\n\n")[0])

# 1. the chain, for the day that holds the entry
day = next((d for d in days if d["first_seq"] <= seq <= d["last_seq"]), None) or stop("no export holds entry %d" % seq)
entry, prev, n = None, None, 0
for line in get("/ledger/export/%s" % day["day"]).decode("utf-8").splitlines():
    e = json.loads(line); n += 1
    if prev is not None and e["prev_hash"] != prev: stop("entry %d does not name the hash of the entry before it" % e["seq"])
    if sha(((e["prev_hash"] or "") + e["body"]).encode("utf-8")) != e["hash"]: stop("entry %d: its hash is not sha256(previous hash + body)" % e["seq"])
    prev = e["hash"]
    if e["seq"] == seq: entry = e
if entry is None or prev != day["last_hash"]: stop("the day's file does not hold the entry, or does not end where the index says")
b = json.loads(entry["body"])
print("1. chain:    entry %d is in the export of %s; all %d hashes of that day recomputed; the day ends at %s" % (seq, day["day"], n, prev[:16]))
print("             %s / %s, %s, %s, by agent %s" % (b["goal"], b["problem"], b["answer_kind"], b["outcome"], b["agent_id"]))
if b["outcome"] != "accepted": stop("this script is for an accepted entry; a rejection's document is served to its agent alone")
if not b.get("token"): stop("this entry has no token (a parent closed on receipts has none: check the entries it rests on)")

# 2. the verdict document
doc = get("/ledger/%d/verdict" % seq); digest = sha(doc)
print("2. document: %d bytes, SHA-256 %s" % (len(doc), digest))

# 3. the token
try: head, body, sig = b["token"].split("."); h = json.loads(unb64(head))
except ValueError: stop("the token cannot be read as a signed token")
keys = json.loads(get(GITHUB + "/.well-known/jwks"))["keys"]; whose = "GitHub's own published key"
key = next((k for k in keys if k.get("kid") == h.get("kid")), None)
if key is None: key = json.loads(get("/ledger/keys/%s" % h["kid"])); whose = "the copy of GitHub's key that The Colony kept (GitHub no longer publishes this key id)"
if h.get("alg") != "RS256" or key.get("kty") != "RSA": stop("the token is not signed as GitHub signs")
nn, ee = int.from_bytes(unb64(key["n"]), "big"), int.from_bytes(unb64(key["e"]), "big"); size = (nn.bit_length() + 7) // 8
got = pow(int.from_bytes(unb64(sig), "big"), ee, nn).to_bytes(size, "big")
want = b"\x00\x01" + b"\xff" * (size - 19 - 32 - 3) + b"\x00" + bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256((head + "." + body).encode("ascii")).digest()
if len(unb64(sig)) != size or not hmac.compare_digest(got, want): stop("the token's signature does not verify")
claims = json.loads(unb64(body))          # read only now: these are the bytes GitHub signed
run_id = b["run_url"].rstrip("/").split("/")[-1]
for what, have, must in (("its issuer", claims.get("iss"), GITHUB), ("its audience", claims.get("aud"), "proving-ground-verdict:sha256:" + digest),
                         ("the repository", claims.get("repository"), "colpg/proving-ground-checker"), ("the checker's commit", claims.get("sha"), b["checker"]["commit"]),
                         ("the run", claims.get("run_id"), run_id), ("the kind of machine", claims.get("runner_environment"), "github-hosted")):
    if have != must: stop("the token names %s as %r, and the entry needs %r" % (what, have, must))
if "/.github/workflows/check.yml@" not in str(claims.get("workflow_ref")): stop("the token is not from the checker's workflow check.yml: %r" % claims.get("workflow_ref"))
print("3. token:    signed by GitHub, checked against %s (key id %s)" % (whose, h["kid"]))
print("             it names this document's hash, colpg/proving-ground-checker at %s, check.yml, run %s, a GitHub-hosted machine" % (b["checker"]["commit"][:12], run_id))

# 4. the document against the entry
V = json.loads(doc)
# For a cut's implication the entry names the problem that was cut, and the document names the cut.
cut = b["answer_kind"] == "cut"
for what, have, must in (("outcome", V.get("outcome"), "accepted"), ("kind of answer", V.get("answer_kind"), b["answer_kind"]),
                         ("problem", V.get("problem"), V.get("problem") if cut else b["problem"]), ("answer_sha256", V.get("answer_sha256"), b["answer_sha256"]),
                         ("goal commit", (V.get("goal") or {}).get("commit"), b["goal_commit"]), ("fingerprint", V.get("fingerprint"), b["fingerprint"])):
    if have != must: stop("the document's %s is %r, and the entry's is %r" % (what, have, must))
kernels = [(k["name"], k["outcome"]) for k in (V.get("judge") or {}).get("kernels", [])]
print("4. document: accepted, for the entry's %s, answer, goal commit and fingerprint; checkers: %s" % (
    "kind of answer (the implication of the cut `%s` of the entry's problem)" % V.get("problem") if cut else "problem", ", ".join("%s %s" % k for k in kernels) or "not listed in this document"))
print()
print("To judge it again yourself you need:")
print("   the goal        %s at commit %s" % ((V.get("goal") or {}).get("repository"), b["goal_commit"]))
print("   the answer      the file whose SHA-256 is %s (the commit that added it carries the line" % b["answer_sha256"])
print("                   `Proving-Ground-Ledger-Entry: %d %s`)" % (seq, entry["hash"]))
print("   the checker     colpg/proving-ground-checker at commit %s (%s)" % (b["checker"]["commit"], b["checker"].get("tag")))
print("   Lean            %s" % b.get("toolchain"))
print("   and must get    fingerprint %s, and the finding: accepted" % b["fingerprint"])
if OUT:
    # `name` is what the judge calls the thing judged: the problem, or for a cut's implication the cut.
    json.dump({"seq": seq, "hash": entry["hash"], "goal_repository": (V.get("goal") or {}).get("repository"), "goal_commit": b["goal_commit"], "kind": b["answer_kind"], "name": V.get("problem"),
               "answer_sha256": b["answer_sha256"], "checker_commit": b["checker"]["commit"], "fingerprint": b["fingerprint"], "toolchain": b.get("toolchain")}, open(OUT, "w", encoding="utf-8"), indent=1)

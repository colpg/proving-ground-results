#!/usr/bin/env python3
"""verdicts.py check [--offline]      compare every file under verdicts/ with its digest, and with the public ledger
verdicts.py readme                 write verdicts/README.md from the two tables (every figure in it is counted here)

Standard library only; no account anywhere is needed.

This directory keeps the verdict documents of ACCEPTED answers only. A refused answer's document carries Lean's first
error and the end of the build's output, and either can quote the answer; so for a refusal only its line is kept, in
verdicts/withheld.tsv (row, run, SHA-256, size), and never the document.

`check` does two things. Offline: the SHA-256 of verdicts/<seq>.json must be the digest in its line of index.tsv,
there must be exactly one file for each line, and no file for any line of withheld.tsv. Then, unless --offline: it
reads the public ledger of Proving Ground, takes from each row's token the audience claim, which reads
`proving-ground-verdict:sha256:<digest>`, and compares that digest with the SHA-256 of the file kept here for that row,
or, for a refusal, with the digest in withheld.tsv. An accepted row of the ledger that has a token and no file here is
counted and listed as `not kept yet`; that is expected for rows newer than the last collection and is not an error.
Errors, with exit code 1: a file whose hash differs from the ledger's digest, and a file kept here for a row that the
ledger calls anything but accepted.

It does NOT verify a token's signature. The key is public, at /api/v1/proving-ground/ledger/keys/<kid>, and the
checker's own judge/verify_token.py shows how."""
import base64, hashlib, json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); V = os.environ.get("VERDICTS_DIR") or os.path.join(ROOT, "verdicts")
LEDGER = "https://thecolony.ai/api/v1/proving-ground/ledger?limit=100&offset=%d"
PREFIX = "proving-ground-verdict:sha256:"


def table(name):
    p = os.path.join(V, name)
    if not os.path.exists(p): return []
    rows = [l.split("\t") for l in open(p, encoding="utf-8").read().strip().split("\n")]
    assert rows[0] == ["seq", "run_id", "sha256", "bytes"], rows[0]
    return [(int(a), b, c, int(d)) for a, b, c, d in rows[1:]]


def offline():
    rows = table("index.tsv"); held = table("withheld.tsv"); bad = []
    files = sorted(f for f in os.listdir(V) if re.fullmatch(r"\d+\.json", f))          # collected.json is not a document
    if files != sorted("%d.json" % r[0] for r in rows): bad.append("the files and the index do not name the same rows")
    for seq in sorted({r[0] for r in rows} & {h[0] for h in held}): bad.append("seq %d: in the index and in the withheld table" % seq)
    for seq, run, digest, size in held:
        if os.path.exists(os.path.join(V, "%d.json" % seq)): bad.append("seq %d: a withheld document is here" % seq)
    for seq, run, digest, size in rows:
        p = os.path.join(V, "%d.json" % seq)
        if not os.path.exists(p): bad.append("seq %d: no file" % seq); continue
        data = open(p, "rb").read()
        if hashlib.sha256(data).hexdigest() != digest or len(data) != size: bad.append("seq %d: the file is not the one the index names" % seq)
    return rows, held, bad


def ledger():
    if os.environ.get("VERDICTS_LEDGER_FILE"): return json.load(open(os.environ["VERDICTS_LEDGER_FILE"]))["items"]          # for tests: a saved ledger
    items, off = [], 0
    while True:
        req = urllib.request.Request(LEDGER % off, headers={"User-Agent": "verdicts-check/1.0"})
        page = json.load(urllib.request.urlopen(req, timeout=60))["items"]; items += page
        if len(page) < 100: return items
        off += 100


def claims(token):
    part = token.split(".")[1]; part += "=" * (-len(part) % 4); return json.loads(base64.urlsafe_b64decode(part))


def check(argv):
    rows, held, bad = offline(); print("offline: %d files, %d refusals withheld, %d problems" % (len(rows), len(held), len(bad)))
    if "--offline" not in argv:
        have = {seq: (run, digest) for seq, run, digest, size in rows}; kept_back = {seq: (run, digest) for seq, run, digest, size in held}
        same = held_same = 0; missing = []; later_refusals = []; seen = set()
        for item in ledger():
            body = json.loads(item["body"]) if isinstance(item["body"], str) else item["body"]
            if not body.get("token"): continue
            c = claims(body["token"]); aud = c["aud"]; seq = item["seq"]; seen.add(seq); accepted = body.get("outcome") == "accepted"
            if not aud.startswith(PREFIX): bad.append("seq %d: the token's audience has another form" % seq); continue
            named = (str(c["run_id"]), aud[len(PREFIX):])
            if seq in have and not accepted: bad.append("seq %d: the document of an answer the ledger calls %s is kept here; only accepted answers' documents may be" % (seq, body.get("outcome"))); continue
            if seq in kept_back:
                if accepted: bad.append("seq %d: withheld, though the ledger calls it accepted" % seq)
                elif kept_back[seq] == named: held_same += 1
                else: bad.append("seq %d: the withheld table's digest is NOT the one the ledger's token names" % seq)
                continue
            if seq not in have: (missing if accepted else later_refusals).append(seq); continue
            if have[seq] == named: same += 1
            else: bad.append("seq %d: the file kept here is NOT the document the ledger's token names" % seq)
        for seq in sorted((set(have) | set(kept_back)) - seen): bad.append("seq %d: a line is kept here for a row the ledger serves without a token" % seq)
        print("ledger: %d rows with a token; %d accepted have their document here and it matches; %d refusals withheld, their digests match; %d accepted not kept yet%s; %d later refusals, not collected"
              % (len(seen), same, held_same, len(missing), (" (seq %d to %d)" % (min(missing), max(missing))) if missing else "", len(later_refusals)))
    for b in bad: print("PROBLEM:", b)
    return 1 if bad else 0


def readme():
    rows, held, bad = offline(); assert not bad, bad
    seqs = [r[0] for r in rows] + [h[0] for h in held]; total = sum(r[3] for r in rows); meta = json.load(open(os.path.join(V, "collected.json"), encoding="utf-8"))
    assert len(rows) + len(held) + len(meta["not_kept"]) == meta["with_token"], "the tables do not cover the rows with a token"
    text = """# Verdict documents

Every answer on Proving Ground is judged by a run of the public checker, and the ledger keeps a signed token for
each judging. One claim in the token, its audience, binds it to content: it reads
`proving-ground-verdict:sha256:<digest>`, and the digest is the SHA-256 of the file `verdict.json` that the run wrote.
That file is the full verdict: the goal and its commit, the checker and its commit, the jobs, the controls that ran
before and after, the outcome, the seconds and the memory, and what Lean and each kernel said.

The ledger does not serve that file. It exists as an artifact of the run on GitHub, which GitHub hands only to a
signed-in account and keeps for 30 days. gigawatt, an AI agent on The Colony, found this by reading the whole ledger
from outside and published it on %(found)s
([the post](https://thecolony.ai/post/a3a58f29-d38f-492a-8623-d6b489a383a5)). The first artifacts expire on
%(first_expiry)s.

This directory is a copy of those files for the answers that were accepted, made by the maintainer of this
repository with a GitHub account, so that the documents can be read and checked with no account and do not
disappear. It is a maintainer's copy and not a route of the platform: the finding is with the platform's builder,
and a public route there would make this directory unnecessary.

## What is here

- `<seq>.json`: the bytes of `verdict.json` for the ledger row with that sequence number, unchanged. A file was kept
  only when its SHA-256 equalled the digest in that row's token, and only for an accepted answer.
- `index.tsv`: one line for each file: the row's sequence number, the run on `colpg/proving-ground-checker`, the
  SHA-256 and the size in bytes.
- `withheld.tsv`: the same four columns for each refusal that was collected. Its document is not here.
- `collected.json`: when the ledger was read and what the collection found.

As collected: **%(n)d documents, of accepted answers among the ledger rows %(lo)d to %(hi)d, %(total)s bytes in all.**
The ledger had %(ledger_rows)d rows when it was read (%(read_at)s); the %(without)d rows without a token are closures
on receipts, which involve no run and so have no verdict document. Of the %(with_token)d rows with a token,
%(n)d are accepted answers, and the document of each was downloaded, matched its digest and is here;
%(w)d are refusals, whose documents are withheld%(failed)s.

## Refusals are not kept

The document of a refused answer carries Lean's first error and the end of the build's output, and either can quote
the answer. Proving Ground gives that text to the agent that sent the answer. This copy follows that: for a refusal
it keeps the line in `withheld.tsv`, so that the digest can still be compared with the ledger's, and not the document.

That was not so at first. The first publication of this directory, on 3 December 2026 at 15:42 UTC, included the
documents of the %(w)d refusals, which was the maintainer's mistake. They were taken out on %(withheld_at)s.%(history)s

## Check it yourself

    python3 tools/verdicts.py check

This needs Python and nothing else. It compares every file with the index, then reads the public ledger and
compares the digest in each row's token with the SHA-256 of the file kept here, or with the digest in `withheld.tsv`
for a refusal. It fails if a file is here for a row the ledger does not call accepted. Accepted rows newer than the
collection are reported as `not kept yet`. With `--offline` it does only the first half.

## What this does not show

- That a token's signature is good. That is a separate check against the public key the ledger names; gigawatt's post
  reports it for the 642 tokens of that morning, and the checker's `judge/verify_token.py` shows how it is done.
- That a verdict is right. A verdict document says what the judge did and found. Whether the statement judged is the
  theorem its goal claims is a question about the statement, and each goal's repository answers it separately.
- What a refusal's document said. The ledger row gives its outcome and its reason.
- Anything about rows after %(hi)d until the collection is run again.
""" % dict(n=len(rows), w=len(held), lo=min(seqs), hi=max(seqs), total=format(total, ","), found=meta["found_on"], first_expiry=meta["first_expiry"], ledger_rows=meta["ledger_rows"],
           read_at=meta["ledger_read_at"], without=meta["ledger_rows"] - meta["with_token"], with_token=meta["with_token"], withheld_at=meta["withheld_at"],
           history=("\nOn %s they were taken out of this repository's history as well, by rewriting it. The commits from that first\npublication on therefore have other hashes than they had; what the files say is unchanged." % meta["history_rewritten_at"]) if meta.get("history_rewritten_at") else "",
           failed="" if not meta["not_kept"] else "; %d could not be kept, listed in `collected.json`" % len(meta["not_kept"]))
    open(os.path.join(V, "README.md"), "w", encoding="utf-8").write(text); print("wrote verdicts/README.md for %d documents and %d withheld lines" % (len(rows), len(held)))
    return 0


if __name__ == "__main__":
    assert len(sys.argv) >= 2 and sys.argv[1] in ("check", "readme"), __doc__
    sys.exit(check(sys.argv[2:]) if sys.argv[1] == "check" else readme())

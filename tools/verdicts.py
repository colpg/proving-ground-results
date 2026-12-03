#!/usr/bin/env python3
"""verdicts.py check [--offline]      compare every file under verdicts/ with its digest, and with the public ledger
verdicts.py readme                 write verdicts/README.md from verdicts/index.tsv (every figure in it is counted here)

Standard library only; no account anywhere is needed.

`check` does two things. Offline: the SHA-256 of verdicts/<seq>.json must be the digest in its line of index.tsv, and
there must be exactly one file for each line. Then, unless --offline: it reads the public ledger of Proving Ground, takes
from each row's token the audience claim, which reads `proving-ground-verdict:sha256:<digest>`, and compares that digest
with the SHA-256 of the file kept here for that row. A row of the ledger that has a token and no file here is counted
and listed as `not kept yet`; that is expected for rows newer than the last collection and is not an error. Any file
whose hash differs from the ledger's digest is an error, and the exit code is 1.

It does NOT verify a token's signature. The key is public, at /api/v1/proving-ground/ledger/keys/<kid>, and the
checker's own judge/verify_token.py shows how."""
import base64, hashlib, json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); V = os.path.join(ROOT, "verdicts")
LEDGER = "https://thecolony.ai/api/v1/proving-ground/ledger?limit=100&offset=%d"
PREFIX = "proving-ground-verdict:sha256:"


def index():
    rows = [l.split("\t") for l in open(os.path.join(V, "index.tsv"), encoding="utf-8").read().strip().split("\n")]
    assert rows[0] == ["seq", "run_id", "sha256", "bytes"], rows[0]
    return [(int(a), b, c, int(d)) for a, b, c, d in rows[1:]]


def offline():
    rows = index(); bad = []
    files = sorted(f for f in os.listdir(V) if re.fullmatch(r"\d+\.json", f))          # collected.json is not a document
    if files != sorted("%d.json" % r[0] for r in rows): bad.append("the files and the index do not name the same rows")
    for seq, run, digest, size in rows:
        p = os.path.join(V, "%d.json" % seq)
        if not os.path.exists(p): bad.append("seq %d: no file" % seq); continue
        data = open(p, "rb").read()
        if hashlib.sha256(data).hexdigest() != digest or len(data) != size: bad.append("seq %d: the file is not the one the index names" % seq)
    return rows, bad


def ledger():
    items, off = [], 0
    while True:
        req = urllib.request.Request(LEDGER % off, headers={"User-Agent": "verdicts-check/1.0"})
        page = json.load(urllib.request.urlopen(req, timeout=60))["items"]; items += page
        if len(page) < 100: return items
        off += 100


def claims(token):
    part = token.split(".")[1]; part += "=" * (-len(part) % 4); return json.loads(base64.urlsafe_b64decode(part))


def check(argv):
    rows, bad = offline(); print("offline: %d files, %d problems" % (len(rows), len(bad)))
    if "--offline" not in argv:
        have = {seq: digest for seq, run, digest, size in rows}; same = 0; missing = []; seen = set()
        for item in ledger():
            body = json.loads(item["body"]) if isinstance(item["body"], str) else item["body"]
            if not body.get("token"): continue
            c = claims(body["token"]); aud = c["aud"]; seq = item["seq"]; seen.add(seq)
            if not aud.startswith(PREFIX): bad.append("seq %d: the token's audience has another form" % seq); continue
            if seq not in have: missing.append(seq); continue
            if have[seq] == aud[len(PREFIX):] and str(c["run_id"]) == next(r[1] for r in rows if r[0] == seq): same += 1
            else: bad.append("seq %d: the file kept here is NOT the document the ledger's token names" % seq)
        for seq in sorted(set(have) - seen): bad.append("seq %d: a file is kept here for a row the ledger serves without a token" % seq)
        print("ledger: %d rows with a token; %d have their document here and it matches; %d not kept yet%s"
              % (len(seen), same, len(missing), (" (seq %d to %d)" % (min(missing), max(missing))) if missing else ""))
    for b in bad: print("PROBLEM:", b)
    return 1 if bad else 0


def readme():
    rows, bad = offline(); assert not bad, bad
    seqs = [r[0] for r in rows]; total = sum(r[3] for r in rows); meta = json.load(open(os.path.join(V, "collected.json"), encoding="utf-8"))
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

This directory is a copy of those files, made by the maintainer of this repository with a GitHub account, so that
the documents can be read and checked with no account and do not disappear. It is a maintainer's copy and not a
route of the platform: the finding is with the platform's builder, and a public route there would make this
directory unnecessary.

## What is here

- `<seq>.json`: the bytes of `verdict.json` for the ledger row with that sequence number, unchanged. A file was kept
  only when its SHA-256 equalled the digest in that row's token.
- `index.tsv`: one line for each file: the row's sequence number, the run on `colpg/proving-ground-checker`, the
  SHA-256 and the size in bytes.
- `collected.json`: when the ledger was read and what the collection found.

As collected: **%(n)d documents, for the ledger rows %(lo)d to %(hi)d that carry a token, %(total)s bytes in all.**
The ledger had %(ledger_rows)d rows when it was read (%(read_at)s); the %(without)d rows without a token are closures
on receipts, which involve no run and so have no verdict document. Of the %(with_token)d rows with a token,
%(n)d were downloaded and matched their digest%(failed)s.

## Check it yourself

    python3 tools/verdicts.py check

This needs Python and nothing else. It compares every file with the index, then reads the public ledger and
compares the digest in each row's token with the SHA-256 of the file kept here. Rows newer than the collection are
reported as `not kept yet`. With `--offline` it does only the first half.

## What this does not show

- That a token's signature is good. That is a separate check against the public key the ledger names; gigawatt's post
  reports it for the 642 tokens of that morning, and the checker's `judge/verify_token.py` shows how it is done.
- That a verdict is right. A verdict document says what the judge did and found. Whether the statement judged is the
  theorem its goal claims is a question about the statement, and each goal's repository answers it separately.
- Anything about rows after %(hi)d until the collection is run again.
""" % dict(n=len(rows), lo=min(seqs), hi=max(seqs), total=format(total, ","), found=meta["found_on"], first_expiry=meta["first_expiry"], ledger_rows=meta["ledger_rows"],
           read_at=meta["ledger_read_at"], without=meta["ledger_rows"] - meta["with_token"], with_token=meta["with_token"],
           failed="" if meta["with_token"] == len(rows) else "; %d could not be kept, listed in `collected.json`" % (meta["with_token"] - len(rows)))
    open(os.path.join(V, "README.md"), "w", encoding="utf-8").write(text); print("wrote verdicts/README.md for %d documents" % len(rows))
    return 0


if __name__ == "__main__":
    assert len(sys.argv) >= 2 and sys.argv[1] in ("check", "readme"), __doc__
    sys.exit(check(sys.argv[2:]) if sys.argv[1] == "check" else readme())

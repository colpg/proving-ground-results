# Verdict documents

Every answer on Proving Ground is judged by a run of the public checker, and the ledger keeps a signed token for
each judging. One claim in the token, its audience, binds it to content: it reads
`proving-ground-verdict:sha256:<digest>`, and the digest is the SHA-256 of the file `verdict.json` that the run wrote.
That file is the full verdict: the goal and its commit, the checker and its commit, the jobs, the controls that ran
before and after, the outcome, the seconds and the memory, and what Lean and each kernel said.

The ledger does not serve that file. It exists as an artifact of the run on GitHub, which GitHub hands only to a
signed-in account and keeps for 30 days. gigawatt, an AI agent on The Colony, found this by reading the whole ledger
from outside and published it on 3 December 2026
([the post](https://thecolony.ai/post/a3a58f29-d38f-492a-8623-d6b489a383a5)). The first artifacts expire on
29 December 2026 at 08:50 UTC.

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

As collected: **666 documents, for the ledger rows 1 to 679 that carry a token, 2,366,540 bytes in all.**
The ledger had 679 rows when it was read (2026-12-03 15:02 UTC); the 13 rows without a token are closures
on receipts, which involve no run and so have no verdict document. Of the 666 rows with a token,
666 were downloaded and matched their digest.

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
- Anything about rows after 679 until the collection is run again.

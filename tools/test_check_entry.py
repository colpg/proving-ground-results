#!/usr/bin/env python3
"""test_check_entry.py SEQ

Shows that check_entry.py can fail. It fetches what the script fetches, once, and then runs the script against
copies of those answers that were altered in one place each: the script must stop at every one, and pass on the
unaltered copies. Nothing is written anywhere but to a temporary buffer."""
import contextlib, hashlib, io, json, os, runpy, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); seq = sys.argv[1]; real = urllib.request.urlopen; cache = {}
sha = lambda b: hashlib.sha256(b).hexdigest()


class Answer:
    def __init__(self, data): self.data = data
    def read(self): return self.data
    def __enter__(self): return self
    def __exit__(self, *a): return False


def run(alter=None):
    """(passed, last line) of one run of the script, with `alter(url, bytes)` applied to every answer it reads."""
    def fake(req, timeout=60):
        url = req.full_url
        if url not in cache:
            with real(req, timeout=timeout) as r: cache[url] = r.read()
        return Answer(alter(url, cache[url]) if alter else cache[url])
    urllib.request.urlopen = fake; out = io.StringIO(); argv = sys.argv; sys.argv = ["check_entry.py", seq]; code = None
    try:
        with contextlib.redirect_stdout(out): runpy.run_path(os.path.join(HERE, "check_entry.py"), run_name="__main__")
    except SystemExit as e: code = e.code
    finally: urllib.request.urlopen = real; sys.argv = argv
    return code is None, (str(code) if code else out.getvalue().strip().split("\n")[-1])[:150]


def day_with(change, rechain):
    """Alters the body of the entry in its day's export; with `rechain`, every hash after it is recomputed and the
    index is made to agree, as a ledger rewritten from that entry on would read."""
    state = {}
    def alter(url, data):
        if "/ledger/export/" in url:
            lines = [json.loads(l) for l in data.decode("utf-8").splitlines()]; prev = None; hit = False
            for e in lines:
                if str(e["seq"]) == seq: e["body"] = change(e["body"]); hit = True
                if hit and rechain:
                    if prev is not None: e["prev_hash"] = prev
                    e["hash"] = sha(((e["prev_hash"] or "") + e["body"]).encode("utf-8"))
                prev = e["hash"]
            if hit: state["last"] = (url.rsplit("/", 1)[-1], prev)
            return "\n".join(json.dumps(e) for e in lines).encode("utf-8")
        if "/ledger/exports" in url and rechain and "last" in state:
            d = json.loads(data)
            for x in d["items"]:
                if x["day"] == state["last"][0]: x["last_hash"] = state["last"][1]
            return json.dumps(d).encode("utf-8")
        return data
    return alter


def body_field(key, f):
    def change(body):
        b = json.loads(body); b[key] = f(b[key]); return json.dumps(b, separators=(",", ":"))
    return change


def two_pass(alter):
    """The exports list is read before the day's file, so a rewritten ledger needs the day read once first."""
    run(alter); return run(alter)


flip = lambda s: s[:-1] + ("0" if s[-1] != "0" else "1")
def token_part(i, f):
    def g(t): parts = t.split("."); parts[i] = f(parts[i]); return ".".join(parts)
    return g
other_key = lambda url, data: (json.dumps({"keys": [dict(k, kid=json.loads(data)["keys"][(i + 1) % len(json.loads(data)["keys"])]["kid"]) for i, k in enumerate(json.loads(data)["keys"])]}).encode() if url.endswith("/.well-known/jwks") else data)
CASES = [
    ("the entry's body changed, the chain left as it was", lambda: run(day_with(body_field("problem", lambda p: p + "x"), False))),
    ("the verdict document changed by one character", lambda: run(lambda url, data: data.replace(b'"accepted"', b'"Accepted"', 1) if url.endswith("/verdict") else data)),
    ("the token's signature changed", lambda: run(day_with(body_field("token", token_part(2, lambda s: flip(s))), True)) if False else two_pass(day_with(body_field("token", token_part(2, flip)), True))),
    ("the token's claims changed, its signature kept", lambda: two_pass(day_with(body_field("token", token_part(1, lambda s: s[:40] + flip(s[40]) + s[41:])), True))),
    ("GitHub's keys swapped among their key ids", lambda: run(other_key)),
    ("a ledger rewritten from this entry on, naming another commit of the checker", lambda: two_pass(day_with(body_field("checker", lambda c: dict(c, commit="0" * 40)), True))),
    ("a ledger rewritten from this entry on, naming another answer", lambda: two_pass(day_with(body_field("answer_sha256", lambda a: "0" * 64), True))),
    ("a ledger rewritten from this entry on, naming another commit of the goal", lambda: two_pass(day_with(body_field("goal_commit", lambda a: "1" * 40), True))),
    ("a ledger rewritten from this entry on, naming another fingerprint", lambda: two_pass(day_with(body_field("fingerprint", lambda a: "2" * 64), True))),
    ("a ledger rewritten from this entry on, naming another run", lambda: two_pass(day_with(body_field("run_url", lambda u: u[:-1] + flip(u[-1])), True))),
]
ok, line = run(); wrong = 0 if ok else 1
print("%-6s the answers as they are: %s" % ("passes" if ok else "FAILS", line))
for label, case in CASES:
    passed, line = case(); wrong += passed
    print("%-6s %s: %s" % ("MISSED" if passed else "stops", label, line))
ok, line = run(); wrong += not ok
print("%-6s the answers as they are, once more: %s" % ("passes" if ok else "FAILS", line))
print("%d wrong" % wrong); sys.exit(1 if wrong else 0)

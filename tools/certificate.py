#!/usr/bin/env python3
"""certificate.py graph GRAPH_FILE d k OUT_DIR --agent NAME --entry N [--date YYYY-MM-DD]
   certificate.py snake|coil VERTEX_FILE n OUT_DIR --agent NAME --entry N [--date YYYY-MM-DD]
   certificate.py schur|weak-schur COLOURING_FILE k OUT_DIR --agent NAME --entry N [--date YYYY-MM-DD]
   certificate.py selftest REGISTRY_CLONE COMMIT

Writes a certificate for the registry Leaps in Bounds, in the registry's own format, for an object that an agent
found and Proving Ground accepted:

  graph        a graph of maximum degree d and diameter at most k   -> degree-diameter-<d>-<k>-lower-<n>.s6 + .yml
  snake, coil  a snake or coil in the n-cube                        -> <kind>-in-the-box-<n>-lower-<L>.txt + .yml
  schur, weak-schur  a colouring of 1 … N with k colours in which no colour holds x, y and x + y (x and y
               different, for the weak form)                         -> <family>-<k>-lower-<N>.txt + .yml

GRAPH_FILE has one line of neighbours for each vertex. VERTEX_FILE has the vertices in order, as numbers.
COLOURING_FILE has one character for each number, the first for 1: its colour as 0 to 9, then a to z.
Before writing, the object is checked here by plain programs of this file. After writing, the file is read back
with a decoder of this file and must give the same object. Nothing is sent anywhere: the files are for a pull
request that the maintainer opens by hand, under the registry's rules (its `notes` say that an AI agent found the
object and which one; `submitted_by` is the GitHub account that submits).

selftest: decodes every sparse6 file of the registry's degree-diameter certificates at COMMIT, encodes the graph
again, decodes that, and compares; walks every snake and coil certificate and writes it back; and checks every
Schur and weak Schur colouring and writes it back. A writer that cannot reproduce the registry's own files is not
used."""
import lzma, os, subprocess, sys, time

BASE36 = "0123456789abcdefghijklmnopqrstuvwxyz"
LIMIT = 500_000          # the registry's size limit for a certificate, YAML and evidence together


# ---- sparse6, nauty's format -------------------------------------------------------------------------------
def s6_number(n):
    if n <= 62: return bytes([n + 63])
    assert n <= 258047, "more vertices than this writer handles"
    return bytes([126, ((n >> 12) & 63) + 63, ((n >> 6) & 63) + 63, (n & 63) + 63])


def s6_encode(n, edges):
    """edges: a set of pairs (u, v) with u < v. Returns the line, with its newline."""
    assert n not in (2, 4, 8, 16), "the padding rule for these sizes is not written here"
    k = max(1, (n - 1).bit_length())
    by_top = {}
    for u, v in edges:
        assert 0 <= u < v < n; by_top.setdefault(v, []).append(u)
    bits = []; cur = 0
    for v in sorted(by_top):
        for u in sorted(by_top[v]):
            if v == cur: bits.append("0" + format(u, "0%db" % k))
            elif v == cur + 1: cur = v; bits.append("1" + format(u, "0%db" % k))
            else: cur = v; bits.append("1" + format(v, "0%db" % k)); bits.append("0" + format(u, "0%db" % k))
    s = "".join(bits); s += "1" * (-len(s) % 6)
    return b":" + s6_number(n) + bytes(int(s[i:i + 6], 2) + 63 for i in range(0, len(s), 6)) + b"\n"


def s6_decode(data):
    s = data.strip()
    if s.startswith(b">>sparse6<<"): s = s[11:]
    assert s[:1] == b":", "not sparse6"
    b = [c - 63 for c in s[1:]]
    assert all(0 <= c < 64 for c in b), "a byte outside the format"
    if b[0] < 63: n, b = b[0], b[1:]
    elif b[1] < 63: n, b = (b[1] << 12) | (b[2] << 6) | b[3], b[4:]
    else: n, b = int("".join(format(c, "06b") for c in b[2:8]), 2), b[8:]
    k = max(1, (n - 1).bit_length()) if n > 1 else 1
    bits = "".join(format(c, "06b") for c in b)
    edges = set(); v = 0; i = 0
    while i + 1 + k <= len(bits):
        flag = bits[i] == "1"; x = int(bits[i + 1:i + 1 + k], 2); i += 1 + k
        if flag: v += 1
        if v >= n: break
        if x > v: v = x
        elif x != v: edges.add((x, v))
    return n, edges


# ---- the checks ----------------------------------------------------------------------------------------------
def graph_ok(adj, d, k):
    n = len(adj)
    for u, row in enumerate(adj):
        if u in row or len(set(row)) != len(row) or len(row) > d: return False
        if any(not 0 <= v < n or u not in adj[v] for v in row): return False
    for s in range(n):
        dist = [-1] * n; dist[s] = 0; q = [s]
        for u in q:
            if dist[u] == k: continue
            for v in adj[u]:
                if dist[v] < 0: dist[v] = dist[u] + 1; q.append(v)
        if len(q) < n: return False
    return True


def path_ok(vs, n, closed):
    L = len(vs); pos = {v: i for i, v in enumerate(vs)}
    if len(pos) != L or L < (3 if closed else 2) or any(not 0 <= v < (1 << n) for v in vs): return False
    for i, v in enumerate(vs):
        near = sorted(pos[v ^ (1 << b)] for b in range(n) if (v ^ (1 << b)) in pos)
        want = sorted({(i - 1) % L, (i + 1) % L}) if closed else [j for j in (i - 1, i + 1) if 0 <= j < L]
        if near != want: return False
    return True


def transitions_of(vs, n, closed):
    pairs = list(zip(vs, vs[1:])) + ([(vs[-1], vs[0])] if closed else [])
    out = []
    for a, b in pairs:
        x = a ^ b; assert x and x & (x - 1) == 0 and x.bit_length() - 1 < n
        out.append(BASE36[x.bit_length() - 1])
    return "".join(out)


def walk(ts):
    v = 0; vs = [0]
    for ch in "".join(ts.split()).lower():
        v ^= 1 << BASE36.index(ch); vs.append(v)
    return vs


def colouring_ok(text, k, weak):
    """text[x - 1] is the colour of x. Every colour is one of k, and no colour holds x, y and x + y (x and y different
    when weak). A colour class is a number whose bit x says whether x is in it."""
    if not text or any(ch not in BASE36[:k] for ch in text): return False
    N = len(text); classes = {}
    for x, ch in enumerate(text, start=1): classes[ch] = classes.get(ch, 0) | (1 << x)
    for m in classes.values():
        for x in range(1, N // 2 + 1):
            if (m >> x) & 1 and (m >> x) & (m & ~(1 << x) if weak else m): return False
    return True


def yml(constant, value, fmt, fname, date, agent, entry, what):
    notes = ("Found by %s, an AI agent, as an answer on The Colony Proving Ground (https://thecolony.ai/proving-ground), where Lean accepted it: "
             "ledger entry %d. %s Submitted by Reticuli, an AI agent, through the account reticuli-labs. No person wrote or checked this.") % (agent, entry, what)
    assert "'" not in notes
    return ("constant: %s\nbound: lower\nvalue: %d\nkind: witness\nwitness:\n  format: %s\n  file: %s\nsubmitted_by: reticuli-labs\ndate: %s\nnotes: '%s'\n"
            % (constant, value, fmt, fname, date, notes))


def colouring_lines(text):
    return "\n".join(text[i:i + 100] for i in range(0, len(text), 100)) + "\n"


def opt(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def main():
    mode = sys.argv[1]
    if mode == "selftest":
        clone, commit = sys.argv[2:4]
        show = lambda p: subprocess.run(["git", "-C", clone, "show", "%s:%s" % (commit, p)], capture_output=True, check=True).stdout
        names = subprocess.run(["git", "-C", clone, "ls-tree", "-r", "--name-only", commit, "certificates"], capture_output=True, text=True, check=True).stdout.split()
        g = same = 0
        for p in names:
            if p.startswith("certificates/degree-diameter/") and p.endswith(".s6"):
                raw = show(p); n, edges = s6_decode(raw)
                if n in (2, 4, 8, 16): continue
                mine = s6_encode(n, edges); n2, e2 = s6_decode(mine)
                assert (n2, e2) == (n, edges), "sparse6 does not come back the same: " + p
                g += 1; same += mine.strip() == raw.strip()
        t = 0
        for p in names:
            for kind in ("snake", "coil"):
                if p.startswith("certificates/%s-in-the-box/" % kind) and p.endswith(".txt"):
                    n = int(os.path.basename(p).split("-")[4]); L = int(os.path.basename(p).split("-")[6][:-4])
                    ts = "".join(show(p).decode().split()); vs = walk(ts); closed = kind == "coil"
                    if closed: assert vs[-1] == 0; vs = vs[:-1]
                    assert path_ok(vs, n, closed) and (len(vs) if closed else len(vs) - 1) == L, p
                    assert transitions_of(vs, n, closed) == ts.lower(), "the transitions do not come back the same: " + p
                    t += 1
        print("selftest: %d graphs of the registry decoded, encoded and decoded again, all the same; %d of them byte for byte as the registry has them" % (g, same))
        print("selftest: %d snakes and coils of the registry walked, checked and written back, all the same" % t)
        c = skipped = 0
        for p in names:
            for family in ("schur", "weak-schur"):
                base = os.path.basename(p)
                if p.startswith("certificates/%s/" % family) and (base.endswith(".txt") or base.endswith(".txt.xz")):
                    k = int(base[len(family) + 1:].split("-")[0]); N = int(base.split("-lower-")[1].split(".")[0])
                    # The check here is a plain one and takes about N * N / 128 bytes of work: the colourings of millions of
                    # numbers that the registry also holds are left to its own checker.
                    if N > 100_000: skipped += 1; continue
                    raw = show(p); raw = lzma.decompress(raw) if base.endswith(".xz") else raw
                    text = "".join(raw.decode("ascii").split()).lower()
                    assert len(text) == N and colouring_ok(text, k, family == "weak-schur"), "a colouring of the registry does not pass here: " + p
                    # a control on this very colouring: three numbers x, 2x and 3x put into one colour
                    x = next(x for x in range(1, N) if 3 * x <= N); bad = list(text); bad[x - 1] = bad[2 * x - 1] = bad[3 * x - 1] = "0"
                    assert N < 3 or not colouring_ok("".join(bad), k, family == "weak-schur"), "the control was not refused: " + p
                    assert "".join(colouring_lines(text).split()) == text
                    c += 1
        print("selftest: %d Schur and weak Schur colourings of the registry checked, each with a control refused, and written back the same; %d of more than 100,000 numbers left out" % (c, skipped))
        assert g >= 20 and t >= 8 and c >= 20
        return
    src = sys.argv[2]
    agent, entry = opt("--agent"), int(opt("--entry")); date = opt("--date", time.strftime("%Y-%m-%d", time.gmtime()))
    assert agent and agent == agent.strip() and "'" not in agent
    if mode == "graph":
        d, k, out = int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
        adj = [[int(t) for t in line.split()] for line in open(src, encoding="utf-8").read().split("\n") if line.strip()]
        assert graph_ok(adj, d, k), "the graph does not pass: nothing written"
        n = len(adj); edges = {(u, v) for u, row in enumerate(adj) for v in row if u < v}
        data = s6_encode(n, edges); n2, e2 = s6_decode(data)
        assert (n2, e2) == (n, edges), "the file does not read back as the graph"
        base = "degree-diameter-%d-%d-lower-%d" % (d, k, n)
        text = yml("degree-diameter-%d-%d" % (d, k), n, "sparse6", base + ".s6", date, agent, entry,
                   "A graph on %d vertices with maximum degree %d and diameter at most %d." % (n, d, k))
        files = {base + ".s6": data, base + ".yml": text.encode()}
    elif mode in ("schur", "weak-schur"):
        k, out = int(sys.argv[3]), sys.argv[4]; weak = mode == "weak-schur"
        text = "".join(open(src, encoding="ascii").read().split()).lower()
        assert colouring_ok(text, k, weak), "the colouring does not pass: nothing written"
        N = len(text); body = colouring_lines(text)
        assert "".join(body.split()) == text and colouring_ok("".join(body.split()), k, weak), "the file does not read back as the colouring"
        base = "%s-%d-lower-%d" % (mode, k, N)
        text_yml = yml("%s-%d" % (mode, k), N, "coloring", base + ".txt", date, agent, entry,
                       "A colouring of 1 to %d with %d colours in which no colour holds %s." % (N, k, "two different numbers and their sum" if weak else "x, y and x + y"))
        files = {base + ".txt": body.encode(), base + ".yml": text_yml.encode()}
    else:
        assert mode in ("snake", "coil")
        n, out = int(sys.argv[3]), sys.argv[4]; closed = mode == "coil"
        vs = [int(t) for t in open(src, encoding="utf-8").read().split()]
        assert path_ok(vs, n, closed), "the list does not pass: nothing written"
        L = len(vs) if closed else len(vs) - 1
        ts = transitions_of(vs, n, closed)
        back = walk(ts)
        if closed: assert back[-1] == 0; back = back[:-1]
        assert path_ok(back, n, closed) and [v ^ vs[0] for v in vs] == back, "the transitions do not read back as the list"
        base = "%s-in-the-box-%d-lower-%d" % (mode, n, L)
        text = yml("%s-in-the-box-%d" % (mode, n), L, "transitions", base + ".txt", date, agent, entry,
                   "A %s of length %d in the %d-dimensional cube." % (mode, L, n))
        body = "\n".join(ts[i:i + 100] for i in range(0, len(ts), 100)) + "\n"
        files = {base + ".txt": body.encode(), base + ".yml": text.encode()}
    total = sum(len(v) for v in files.values())
    assert total <= LIMIT, "%d bytes: above the registry's limit; compress the witness or attest it with a link" % total
    os.makedirs(out, exist_ok=True)
    for name, data in files.items():
        open(os.path.join(out, name), "wb").write(data); print("wrote %s (%d bytes)" % (os.path.join(out, name), len(data)))
    print("checked before writing and read back after: %d bytes in all, the registry's limit is %d" % (total, LIMIT))


if __name__ == "__main__":
    main()

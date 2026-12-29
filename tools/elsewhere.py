#!/usr/bin/env python3
"""elsewhere.py check | baseline [ID ...] | page          has an open question of Proving Ground been answered somewhere else?

Some of Proving Ground's open questions have a keeper with a table, and the goal's own repository compares with that
table every day (its `tools/check_sources.py`). The others have no table to compare with. For those, this script watches
the places where an answer would most likely show: the question's record on Left to Solve, a sequence's entry in the OEIS,
a collection's repository, the thread where a keeper was told, the newest papers on arXiv for a narrow search, and the
repositories that GitHub's search finds for a few words.

  check      reads every place named in sourcing/watch.json again and compares what it finds with
             sourcing/elsewhere_baseline.json, which holds what was there when the maintainer last read it. Prints one
             line for each place. Exit 0: nothing moved. Exit 1: a place moved (a line says MOVED and what is new).
             Exit 2: a place could not be read, which is not a clean bill.
  baseline   reads every place and writes the baseline. The maintainer runs it AFTER reading what moved, never before.
             With ids, it reads only those places and leaves what the baseline holds for the others as it is: for
             the places that were read, when another place cannot be reached that day.
  page       writes sourcing/ELSEWHERE.md from the two files: what is watched for which problems, and when each was read.

A place that moved says that there is something to read, and no more: a new paper on a topic is seldom an answer, and an
answer that is in no such place will not be seen here at all. What is fetched is read as text; nothing in it is run.
Standard library only. With GITHUB_TOKEN in the environment GitHub's API is asked with it (public data only)."""
import datetime, hashlib, json, os, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCH = os.environ.get("ELSEWHERE_WATCH") or os.path.join(ROOT, "sourcing", "watch.json")
BASE = os.environ.get("ELSEWHERE_BASELINE") or os.path.join(ROOT, "sourcing", "elsewhere_baseline.json")
SAVED = os.environ.get("ELSEWHERE_SAVED")          # for tests: a directory of saved answers, one file for each place, read in place of the network
UA = "Mozilla/5.0 (compatible; generic-client)"


def fetch(url, key):
    if SAVED: return open(os.path.join(SAVED, key), encoding="utf-8").read()
    headers = {"User-Agent": UA, "Accept": "*/*"}
    if url.startswith("https://api.github.com/") and os.environ.get("GITHUB_TOKEN"): headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r: return r.read().decode("utf-8", errors="replace")
        except Exception as e:
            last = e; time.sleep(5 * (attempt + 1))
    raise last


def read(w):
    """What a place shows now: (a small value that changes when the place moves, a line in words)."""
    k = w["kind"]
    if k == "left_to_solve":
        raw = fetch("https://lefttosolve.com/api/problems/" + urllib.parse.quote(w["id_there"], safe=""), w["id"]); d = json.loads(raw); d = (d.get("problem") or d) if isinstance(d, dict) else d
        # an answer without its list of steps is no reading: it must never be counted as a list of no steps
        assert isinstance(d, dict) and isinstance(d.get("steps"), list), "the answer holds no list of steps (%d bytes, it begins %r)" % (len(raw.encode("utf-8")), raw[:80])
        steps = d["steps"]; solved = sorted(s["id"] for s in steps if s.get("solved"))
        # The number of steps FILED is in the words and not in the value that is compared: a step somebody filed settles nothing, the
        # number changed three times on 2026-12-29 (15, 27, 23), and each change made this reading fail. What is watched: solved, and which steps are proved.
        return {"solved": bool(d.get("solution")), "steps_solved": solved}, "%s; %d steps filed, %d of them proved" % ("SOLVED there" if d.get("solution") else "open there", len(steps), len(solved))
    if k == "oeis":
        d = json.loads(fetch("https://oeis.org/search?q=id:%s&fmt=json" % w["sequence"], w["id"])); r = d[0] if isinstance(d, list) else d["results"][0]
        return {"revision": r["revision"], "terms": len(r["data"].split(","))}, "revision %s of %s, %d terms" % (r["revision"], r["time"][:10], len(r["data"].split(",")))
    if k == "github_commits":
        d = json.loads(fetch("https://api.github.com/repos/%s/commits?per_page=1%s" % (w["repository"], ("&path=" + urllib.parse.quote(w["path"])) if w.get("path") else ""), w["id"]))
        return {"sha": d[0]["sha"]}, "newest commit %s of %s" % (d[0]["sha"][:7], d[0]["commit"]["committer"]["date"][:10])
    if k == "github_circuits":
        # A collection of circuits whose file names carry the function, the basis, the number of inputs and the size. Its newest commit
        # moves daily; what matters here is a SIZE for few inputs, so the value is the list of those names and nothing else.
        d = json.loads(fetch("https://api.github.com/repos/%s/git/trees/HEAD?recursive=1" % w["repository"], w["id"]))
        assert not d.get("truncated"), "the list of files came back cut short"
        names = sorted(x["path"] for x in d["tree"] if x["type"] == "blob" and (lambda m: m and int(m.group(1)) <= w["max_inputs"])(re.search(r"_n0*(\d+)_size\d+\.bench$", x["path"])))
        assert names, "no circuit file was found"
        return {"circuits": names}, "%d circuits for at most %d inputs, their names %s" % (len(names), w["max_inputs"], hashlib.sha256("\n".join(names).encode()).hexdigest()[:12])
    if k == "github_search":
        # Repositories that GitHub's search finds for a few words. A new name in the list is a repository to read:
        # on 2026-12-03 one such repository held, two days old, the answers to five questions offered as open.
        d = json.loads(fetch("https://api.github.com/search/repositories?q=%s&sort=updated&per_page=30" % urllib.parse.quote(w["query"]), w["id"]))
        names = sorted(x["full_name"] for x in d["items"] if x["full_name"] not in w.get("ours", []))
        return {"repositories": names}, "%d repositories: %s" % (len(names), ", ".join(names)[:200] or "none")
    if k == "github_thread":
        d = json.loads(fetch("https://api.github.com/repos/%s/issues/%d" % (w["repository"], w["number"]), w["id"]))
        return {"state": d["state"], "comments": d["comments"]}, "%s, %d comment(s)" % (d["state"], d["comments"])
    if k == "arxiv":
        t = fetch("http://export.arxiv.org/api/query?search_query=%s&sortBy=submittedDate&sortOrder=descending&max_results=5" % urllib.parse.quote(w["query"]), w["id"])
        ids = re.findall(r"<id>http://arxiv\.org/abs/([^<v]+)(?:v\d+)?</id>", t); titles = [re.sub(r"\s+", " ", x) for x in re.findall(r"<entry>.*?<title>(.*?)</title>", t, re.S)]
        assert "<feed" in t, "arXiv did not answer with a feed"
        return {"newest": ids}, "newest: " + ("; ".join("%s %s" % (i, x[:60]) for i, x in zip(ids, titles)) or "nothing matches")
    if k == "page":
        t = fetch(w["address"], w["id"])
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", t)))          # the page's words, without its markup
        m = re.search(w["pattern"], t)
        assert m, "the pattern was not found on the page"
        return {"found": m.group(1) if m.groups() else m.group(0)}, "the page shows: %s" % (m.group(1) if m.groups() else m.group(0))[:80]
    raise AssertionError("no such kind of place: " + k)


def main(mode, only=()):
    W = json.load(open(WATCH, encoding="utf-8"))["watches"]; assert len({w["id"] for w in W}) == len(W), "two places share an id"
    base = json.load(open(BASE, encoding="utf-8")) if os.path.exists(BASE) else {"places": {}}
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    if mode == "page":
        out = ["# Has an open question been answered somewhere else?", "",
               "Made by `tools/elsewhere.py page` from `sourcing/watch.json` and `sourcing/elsewhere_baseline.json`. A program reads each place below",
               "every day ([its runs](https://github.com/colpg/proving-ground-results/actions/workflows/elsewhere.yml) show when it last ran, and each run's page lists what every place returned; this page is not rewritten by a run, so its dates are the maintainer's readings and not the program's) and fails, and",
               "opens an issue, when a place shows something other than what the maintainer last read there. That says there is something to read, and",
               "no more. An answer that is published in none of these places will not be seen here.", "",
               "Questions whose record has a keeper with a table are compared with that table by the goal's own repository, every day:",
               "degree-diameter, schur-numbers, snakes-and-coils, circuit-records, mod3 and sorting-networks each have a workflow `sources` for it.", "",
               "| Goal | Problems | Place | What it is watched for | As the maintainer last read it | Read on |", "| --- | --- | --- | --- | --- | --- |"]
        for w in W:
            b = base["places"].get(w["id"], {})
            out.append("| %s | %s | %s | %s | %s | %s |" % (w["goal"], ", ".join("`%s`" % p for p in w["problems"]) or "all its open questions", w["where"], w["why"], b.get("words", "not read yet").replace("|", "/"), b.get("read_on", "")))
        open(os.path.join(ROOT, "sourcing", "ELSEWHERE.md"), "w", encoding="utf-8").write("\n".join(out) + "\n"); print("wrote sourcing/ELSEWHERE.md for %d places" % len(W)); return 0
    moved = unread = 0; new = {"places": {}}
    assert not only or mode == "baseline", "ids are given with baseline only"
    assert all(i in {w["id"] for w in W} for i in only), "no such place: %s" % ", ".join(i for i in only if i not in {w["id"] for w in W})
    if only: new["places"] = {k: v for k, v in base["places"].items() if k not in only and k in {w["id"] for w in W}}
    for w in W:
        if only and w["id"] not in only: continue
        try: value, words = read(w)
        except Exception as e:
            unread += 1; print("COULD NOT READ %s (%s): %s" % (w["id"], w["where"], str(e)[:160])); continue
        new["places"][w["id"]] = {"value": value, "words": words, "read_on": today}
        if mode == "check":
            was = base["places"].get(w["id"])
            if was is None: moved += 1; print("MOVED %s: never read by the maintainer; now: %s" % (w["id"], words))
            elif was["value"] != value: moved += 1; print("MOVED %s (%s, for %s): was: %s | now: %s" % (w["id"], w["where"], w["goal"], was["words"], words))
            else: print("as read on %s: %s: %s" % (was["read_on"], w["id"], words))
        time.sleep(0 if SAVED else 3)
    if mode == "baseline":
        assert unread == 0, "a place could not be read: no baseline is written from a partial reading"
        new["places"] = {w["id"]: new["places"][w["id"]] for w in W if w["id"] in new["places"]}          # in the order of the watch list
        json.dump(new, open(BASE, "w", encoding="utf-8"), indent=1, ensure_ascii=False); open(BASE, "a").write("\n"); print("baseline written for %d of %d places%s" % (len(only) or len(W), len(W), (" (%s); the others kept as they were" % ", ".join(only)) if only else "")); return 0
    gone = sorted(set(base["places"]) - {w["id"] for w in W})
    print("%d places: %d moved, %d could not be read%s" % (len(W), moved, unread, ("; in the baseline and no longer watched: " + ", ".join(gone)) if gone else ""))
    return 2 if unread else 1 if moved else 0


if __name__ == "__main__":
    assert len(sys.argv) >= 2 and sys.argv[1] in ("check", "baseline", "page") and (len(sys.argv) == 2 or sys.argv[1] == "baseline"), __doc__
    sys.exit(main(sys.argv[1], tuple(sys.argv[2:])))

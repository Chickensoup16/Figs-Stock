#!/usr/bin/env python3
"""Offline smoke test. SYNTHETIC DATA ONLY: checks the code paths, says nothing about FIGS.

    python3 tests/test_pipeline.py [workdir]

1. Runs pull_figs_reddit.py against a fake Arctic Shift (urlopen patched): checks month windows,
   100-per-page pagination, same-second ties, dedupe across queries, raw-JSON cache reuse.
2. Runs analyze_figs.py on the result and checks every output file is written.
"""
import datetime as dt
import io
import json
import os
import random
import sys
import tempfile
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pull_figs_reddit as P  # noqa: E402

random.seed(0)
PHRASES = ["love my figs joggers", "figs wide leg pants are so comfy", "figs sale code this weekend",
           "figs pilling after two washes, returning", "switched to figs from cherokee", "fabletics scrubs are cheaper",
           "watching the pitt and noah wyle wears figs", "first pair of figs as a new grad",
           "mandala vs figs sizing", "figs and prosciutto on toast"]


def fake_corpus():
    items, t0 = [], int(dt.datetime(2025, 3, 1, tzinfo=dt.timezone.utc).timestamp())
    for i in range(1500):
        ts = t0 + random.randint(0, 300 * 86400)
        if i % 50 == 0:
            ts = t0 + 40 * 86400                            # pile of same-second items to test ties
        items.append({"id": f"c{i}", "created_utc": ts, "subreddit": "nursing", "score": random.randint(0, 300),
                      "body": random.choice(PHRASES), "link_id": f"t3_p{i % 90}",
                      "permalink": f"/r/nursing/comments/p{i % 90}/_/c{i}/"})
    return sorted(items, key=lambda d: d["created_utc"])


CORPUS = fake_corpus()
CALLS = []


class FakeResp(io.BytesIO):
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_urlopen(req, timeout=None):
    url = req.full_url
    CALLS.append(url)
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
    if "/time_series" in url:
        data = [{"date": f"2025-{m:02d}-01T00:00:00Z", "value": 5000 + 100 * m} for m in range(3, 13)]
        return FakeResp(json.dumps({"data": data}).encode())
    kind = "comment" if "/comments/" in url else "post"
    if kind == "comment" and int(q["before"]) - int(q["after"]) > 5 * 86400 and random.random() < 0.3:
        import urllib.error as _ue
        # simulate a heavy-query 422
        raise _ue.HTTPError(url, 422, "timeout", {"X-RateLimit-Reset": "0"}, io.BytesIO(b"{}"))
    term = q.get("body") or q.get("query") or ""
    pool = [d for d in CORPUS if int(q["after"]) < d["created_utc"] < int(q["before"])
            and (not term or term.strip('"') in d["body"])]
    if kind == "post":
        pool = [dict(d, id="p" + d["id"], title=d["body"], selftext="", num_comments=3) for d in pool[::7]]
    return FakeResp(json.dumps({"data": pool[: int(q["limit"])]}).encode())


def main():
    work = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
    P.SLEEP = {k: 0 for k in P.SLEEP}
    P.SLOW_SECS = -1
    P.time.sleep = lambda s: None
    urllib.request.urlopen = fake_urlopen
    out = os.path.join(work, "figs.csv")
    argv = ["x", "--start", "2025-03-01", "--end", "2026-01-01", "--out", out, "--raw-dir",
            os.path.join(work, "raw"), "--subs", "nursing", "--competitors", "--volume"]
    sys.argv = argv
    P.main()
    n1 = len(CALLS)
    import csv
    rows = list(csv.DictReader(open(out)))
    ids = [(r["kind"], r["id"]) for r in rows]
    assert len(ids) == len(set(ids)), "duplicate rows"
    # every corpus item containing 'figs' must be found despite same-second ties and pagination
    want = {d["id"] for d in CORPUS if "figs" in d["body"]}
    got = {r["id"] for r in rows if r["kind"] == "comment"}
    assert want <= got, f"missed {len(want - got)} figs comments"
    assert any("|" in r["query"] for r in rows), "multi-query rows should record every query"

    CALLS.clear()
    sys.argv = argv
    P.main()                                               # second run: all from cache
    assert len(CALLS) == 0, f"cache not reused ({len(CALLS)} live calls)"
    print(f"pull OK: {len(rows)} rows, {n1} requests first run, 0 on re-run")

    import analyze_figs as A
    od = os.path.join(work, "output")
    sys.argv = ["x", "--csv", out, "--outdir", od, "--brand-subs"]
    A.main()
    for fn in ["monthly_counts.csv", "share_of_voice.csv", "themes_monthly.csv", "themes_period.csv",
               "distinctive_terms.csv", "sentiment_monthly.csv", "top_posts_by_month.csv", "quote_candidates.csv",
               "coverage_by_month.csv", "fruit_check.csv", "findings.md", "chart_monthly_volume.png",
               "chart_theme_mix.png", "chart_monthly_volume_normalized.png"]:
        assert os.path.getsize(os.path.join(od, fn)) > 0, fn
    fruit = list(csv.DictReader(open(os.path.join(od, "fruit_check.csv"))))
    assert fruit and all("prosciutto" in r["body"] for r in fruit), "fruit filter"
    print(f"analysis OK: outputs in {od}")


if __name__ == "__main__":
    main()

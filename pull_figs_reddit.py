#!/usr/bin/env python3
"""
Pull Reddit posts and comments that mention FIGS (and its competitors) from clinician subreddits,
for a date window, save every raw API response, and write one CSV for analysis.

Standard library only. Typical run:

    python3 pull_figs_reddit.py --start 2025-03-01 --end 2026-11-28 --out data/figs_reddit.csv \
        --competitors --volume --reddit

Sources (all public, no API key):
  arctic   Arctic Shift (arctic-shift.photon-reddit.com). Default primary source. Date-bounded
           search of posts (keyword on title+selftext) and comments (Postgres full-text on body),
           plus /api/time_series for each subreddit's total monthly post/comment volume.
  pullpush PullPush (api.pullpush.io). Same idea, older Pushshift-style API. Use as the primary
           with --source pullpush, or as a second pass with --source both.
  reddit   Reddit's own search.json (--reddit). Posts only, newest ~250 per subreddit, no date
           filter. Cross-check for the most recent months only.

Every HTTP response is cached as JSON under --raw-dir (default data/raw/<source>/<sha1>.json,
with the URL inside). Re-running reuses the cache, so nothing is pulled twice; --refresh-after
YYYY-MM-DD re-fetches only requests whose window ends after that date (recent months fill in
over time on the archives).

Output CSV columns:
  kind (post|comment), id, created_utc, date, month, subreddit, title, text, score,
  num_comments, link_id, permalink, source, query
Also written next to --out:
  <out>_coverage.csv      rows per month x source x kind (so archive gaps are visible)
  <out>_sub_volume.csv    total posts/comments per subreddit per month (--volume)
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SUBREDDITS = [
    "nursing", "StudentNurse", "NewToNursing", "nursepractitioner", "CRNA", "Nurses",
    "medicine", "Residency", "medicalschool", "emergencymedicine", "FamilyMedicine", "anesthesiology",
    "physicianassistant", "PAstudent",
    "Dentistry", "DentalHygiene", "dentalassistant",
    "VetTech", "veterinaryprofession", "Veterinary",
    "sterileprocessing", "Radiology", "respiratorytherapy", "pharmacy", "medlabprofessionals",
    "ems", "Paramedics", "surgicaltech", "phlebotomy", "CNA",
]
# "figs" alone matches FIGS in these subs; the fruit is rare here (analysis flags fruit context).
FIGS_QUERIES = ["figs", "wearfigs"]
POST_ONLY_QUERIES = {"wearfigs"}       # a single token in comment full-text search; mostly appears in post links
# Competitor terms, pulled with the same method so share of voice is not conditioned on FIGS threads.
# Phrases are quoted for Arctic Shift's comment full-text search (websearch_to_tsquery syntax).
COMPETITOR_QUERIES = [
    "fabletics", "mandala", "jaanuu", "cherokee", "barco", '"grey\'s anatomy"', "dickies",
    '"uniform advantage"', "lululemon", "medelita", "skechers scrubs", "healing hands",
]
# Brand-specific subreddits: every post is about FIGS, so the whole window is pulled with no query.
# Only add a name after `--check-subs` shows it is the scrubs brand (r/Figs is fig trees).
# Subreddits whose comment full-text search is slow (2-3 day windows, ~1 request/min); done last.
HEAVY_COMMENT_SUBS = ["nursing", "medicine", "Residency", "medicalschool", "StudentNurse"]
BRAND_SUBS = ["Figsscrubs"]          # confirmed Nov 2026: ~10.6k members, "all things FIGS"
BRAND_SUB_CANDIDATES = ["Figsscrubs", "wearfigs", "Figs"]

# Generic client name, no personal details (Reddit asks for a descriptive UA; keep it non-identifying).
UA = "python:figs-scrubs-research:v2.0 (research script; low volume)"
ARCTIC = "https://arctic-shift.photon-reddit.com"
PULLPUSH = "https://api.pullpush.io/reddit/search/{kind}/"
SLEEP = {"arctic": 2.5, "pullpush": 1.2, "reddit": 2.0}   # seconds between live calls; be polite

RAW_DIR = "data/raw"
REFRESH_AFTER = None        # epoch seconds; cached responses for windows ending after this are re-fetched
STATS = {"live": 0, "cached": 0, "failed": 0}
SLOW_SECS = 4      # a 422 slower than this is a heavy query, not a rate limit
FAILED = []        # requests that never succeeded, written to <out>_failed.txt


def to_ts(s):
    return int(dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp())


def month_of(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m")


# ---------------------------------------------------------------- HTTP with a raw-JSON cache

TIMEOUT = {"_timeout": True}      # returned when a query keeps timing out; caller splits the window


def _wait_from(headers, default):
    try:
        return int(headers.get("X-RateLimit-Reset") or headers.get("Retry-After") or default)
    except (TypeError, ValueError):
        return default


def get(source, url, params, window_end=None, tries=6):
    """GET url?params, returning parsed JSON. Each response is cached on disk; cache hits skip
    the network. A cached response is re-fetched only if its window ends after REFRESH_AFTER.
    Arctic Shift answers HTTP 422 {"error": "Timeout. Maybe slow down a bit"} both when rate-limited
    (fast reply) and when a query is too heavy (slow reply). We wait X-RateLimit-Reset either way;
    after repeated slow time-outs we return TIMEOUT so the caller can split the date window."""
    full = url + "?" + urllib.parse.urlencode(params)
    key = hashlib.sha1(full.encode()).hexdigest()
    path = os.path.join(RAW_DIR, source, key[:2], key + ".json")
    stale = REFRESH_AFTER is not None and window_end is not None and window_end > REFRESH_AFTER
    if os.path.exists(path) and not stale:
        with open(path, encoding="utf-8") as f:
            STATS["cached"] += 1
            js = json.load(f)["response"]
            return TIMEOUT if isinstance(js, dict) and js.get("_timeout") else js

    slow_timeouts = 0
    i = 0
    rate_waits = 0
    while i < tries:
        i += 1
        t0 = time.time()
        try:
            req = urllib.request.Request(full, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                js = json.loads(resp.read().decode("utf-8"))
                hdr = resp.headers
            time.sleep(SLEEP[source])
            if isinstance(js, dict) and js.get("error"):
                print(f"  {source} error '{js['error']}' (try {i + 1})", file=sys.stderr)
                time.sleep(_wait_from(hdr, 10 * (i + 1)) + 1)
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"url": full, "fetched_at": int(time.time()), "response": js}, f)
            STATS["live"] += 1
            return js
        except urllib.error.HTTPError as e:
            if e.code in (422, 429):
                slow = time.time() - t0 > SLOW_SECS
                slow_timeouts += slow
                wait = _wait_from(e.headers, 15 * (i + 1))
                print(f"  {e.code} from {source} ({'slow query' if slow else 'rate limit'}); waiting {wait}s",
                      file=sys.stderr)
                time.sleep(min(wait, 300) + 1)
                if not slow:                                # rate limit: not a failure, just wait
                    rate_waits += 1
                    i -= 1
                    if rate_waits > 60:                     # ~1 hour of nothing but rate limits
                        print("  still rate-limited after ~1h; giving up on this request", file=sys.stderr)
                        break
                if slow_timeouts >= 1:
                    STATS["timeouts"] = STATS.get("timeouts", 0) + 1
                    os.makedirs(os.path.dirname(path), exist_ok=True)   # remember: go straight to a split
                    with open(path, "w", encoding="utf-8") as f:
                        json.dump({"url": full, "fetched_at": int(time.time()), "response": TIMEOUT}, f)
                    return TIMEOUT
                continue
            if e.code in (500, 502, 503, 504, 520, 522, 524):
                time.sleep(10 * (i + 1))
                continue
            print(f"  HTTP {e.code} for {full[:140]}", file=sys.stderr)
            break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as e:
            print(f"  retry after error: {e}", file=sys.stderr)
            time.sleep(10 * (i + 1))
    STATS["failed"] += 1
    FAILED.append(full)
    return None


# ---------------------------------------------------------------- archive search (paged by time)

def month_windows(start, end):
    """Split [start, end) into calendar-month windows. Paging inside a month keeps each request
    small (fewer Arctic Shift time-outs) and makes per-month caching/refresh simple."""
    out, cur = [], dt.datetime.fromtimestamp(start, dt.timezone.utc)
    stop = dt.datetime.fromtimestamp(end, dt.timezone.utc)
    while cur < stop:
        nxt = (cur.replace(day=1) + dt.timedelta(days=32)).replace(day=1, hour=0, minute=0, second=0)
        out.append((int(cur.timestamp()), int(min(nxt, stop).timestamp())))
        cur = nxt
    return out


def week_windows(start, end):
    """Calendar months cut into ~weekly pieces (1-8, 8-15, 15-22, 22-end). Comment full-text search
    on Arctic Shift times out on month-long windows for big subreddits; a week usually works."""
    out = []
    for m0, m1 in month_windows(start, end):
        d0 = dt.datetime.fromtimestamp(m0, dt.timezone.utc)
        cuts = [m0] + [int(d0.replace(day=d).timestamp()) for d in (8, 15, 22)
                       if m0 < int(d0.replace(day=d).timestamp()) < m1] + [m1]
        out += list(zip(cuts, cuts[1:]))
    return out


def search(source, kind, sub, q, start, end):
    """All items of `kind` ('post'|'comment') in r/sub matching q (None = everything) in [start, end).
    Walks forward in time, 100 per page. Posts: one window for the whole range. Comments: quarterly
    windows. Any window that keeps timing out is split in half (down to 3 hours), and the split is cached."""
    if kind == "post":
        windows = [(start, end)]                           # keyword post search is cheap; page through it
    else:                                                  # comment full-text search: quarters, split on time-out
        ms = month_windows(start, end)
        windows = [(ms[i][0], ms[min(i + 2, len(ms) - 1)][1]) for i in range(0, len(ms), 3)]
    rows = []
    for w0, w1 in windows:
        rows += search_window(source, kind, sub, q, w0, w1)
    return rows


def search_window(source, kind, sub, q, w0, w1):
    rows, after = [], w0 - 1                               # 'after' is exclusive
    while True:
        if source == "arctic":
            url = f"{ARCTIC}/api/{'posts' if kind == 'post' else 'comments'}/search"
            p = {"subreddit": sub, "after": after, "before": w1, "limit": 100, "sort": "asc"}
            if q:
                p["query" if kind == "post" else "body"] = q
        else:
            url = PULLPUSH.format(kind="submission" if kind == "post" else "comment")
            p = {"subreddit": sub, "after": after, "before": w1, "size": 100,
                 "sort": "asc", "sort_type": "created_utc"}
            if q:
                p["q"] = q.strip('"')
        js = get(source, url, p, window_end=w1)
        if js is TIMEOUT:
            if w1 - (after + 1) <= 3 * 3600:
                print(f"  giving up on r/{sub} {kind} q={q} {month_of(after + 1)} (3h window still times out)",
                      file=sys.stderr)
                FAILED.append(f"{sub}|{kind}|{q}|{after + 1}|{w1}")
                return rows
            lo = after + 1
            if w1 - lo > 8 * 86400:                        # big window: go straight to ~weekly pieces
                n = -(-(w1 - lo) // (7 * 86400))
                cuts = [lo + i * (w1 - lo) // n for i in range(n)] + [w1]
            else:                                          # a week or less: halve
                cuts = [lo, (lo + w1) // 2, w1]
            for c0, c1 in zip(cuts, cuts[1:]):
                rows += search_window(source, kind, sub, q, c0, c1)
            return rows
        data = (js or {}).get("data") or []
        rows += [norm(kind, d, source, q or "") for d in data]
        if len(data) < 100:
            return rows
        last = int(float(data[-1]["created_utc"]))
        after = last if last > after else after + 1        # dedupe on id handles same-second ties
        if after >= w1:
            return rows


def reddit_search(sub, q):
    rows, token = [], None
    for _ in range(4):                                     # Reddit caps search at ~250 results
        p = {"q": q, "restrict_sr": "on", "sort": "new", "t": "all", "limit": 100, "raw_json": 1}
        if token:
            p["after"] = token
        js = get("reddit", f"https://www.reddit.com/r/{sub}/search.json", p, window_end=time.time())
        if not js or "data" not in js:
            break
        rows += [norm("post", ch["data"], "reddit", q) for ch in js["data"]["children"]]
        token = js["data"].get("after")
        if not token:
            break
    return rows


def reddit_new(sub):
    rows, token = [], None
    for _ in range(10):                                    # /new lists the newest ~1,000 posts
        p = {"limit": 100, "raw_json": 1}
        if token:
            p["after"] = token
        js = get("reddit", f"https://www.reddit.com/r/{sub}/new.json", p, window_end=time.time())
        if not js or "data" not in js:
            break
        rows += [norm("post", ch["data"], "reddit", "") for ch in js["data"]["children"]]
        token = js["data"].get("after")
        if not token:
            break
    return rows


def sub_volume(sub, start, end):
    """Total posts and comments per month in r/sub (Arctic Shift /api/time_series). The response
    shape is not documented, so parse leniently: a list of points with a date and a value."""
    out = []
    for what in ("posts", "comments"):
        js = get("arctic", f"{ARCTIC}/api/time_series",
                 {"key": f"r/{sub}/{what}/count", "precision": "month",
                  "after": dt.datetime.fromtimestamp(start, dt.timezone.utc).strftime("%Y-%m-%d"),
                  "before": dt.datetime.fromtimestamp(end, dt.timezone.utc).strftime("%Y-%m-%d")},
                 window_end=end)
        pts = js.get("data", js) if isinstance(js, dict) else (js or [])
        for pt in pts if isinstance(pts, list) else []:
            if isinstance(pt, dict):
                t = pt.get("date", pt.get("created_utc", pt.get("time", pt.get("key"))))
                v = pt.get("value", pt.get("count", pt.get("doc_count")))
            elif isinstance(pt, (list, tuple)) and len(pt) >= 2:
                t, v = pt[0], pt[1]
            else:
                continue
            if t is None or v is None:
                continue
            if isinstance(t, (int, float)) or str(t).isdigit():
                t = int(t) // (1000 if int(t) > 1e11 else 1)
                m = month_of(t)
            else:
                m = str(t)[:7]
            out.append({"subreddit": sub, "month": m, "kind": what, "count": int(v)})
    return out


def check_subs(names):
    """Print what each candidate subreddit is, so a brand sub can be confirmed before use."""
    for n in names:
        js = get("reddit", f"https://www.reddit.com/r/{n}/about.json", {"raw_json": 1}, window_end=time.time())
        d = (js or {}).get("data") or {}
        a = get("arctic", f"{ARCTIC}/api/subreddits/search", {"subreddit": n, "limit": 1}, window_end=time.time())
        ad = ((a or {}).get("data") or [{}])[0] if a else {}
        print(f"r/{n:16s} reddit: subs={d.get('subscribers')} title={d.get('title')!r} "
              f"desc={(d.get('public_description') or '')[:120]!r}")
        print(f"{'':18s} arctic: subs={ad.get('subscribers')} desc={(ad.get('public_description') or '')[:120]!r}")


def norm(kind, d, source, q):
    ts = int(float(d.get("created_utc", 0) or 0))
    day = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    text = d.get("selftext") if kind == "post" else d.get("body")
    sub = d.get("subreddit") or ""
    if d.get("permalink"):
        link = "https://www.reddit.com" + d["permalink"]
    elif kind == "comment" and d.get("link_id"):
        link = f"https://www.reddit.com/r/{sub}/comments/{d['link_id'].split('_')[-1]}/_/{d.get('id')}/"
    else:
        link = f"https://www.reddit.com/r/{sub}/comments/{d.get('id')}/"
    return {
        "kind": kind,
        "id": d.get("id"),
        "created_utc": ts,
        "date": day.strftime("%Y-%m-%d"),
        "month": day.strftime("%Y-%m"),
        "subreddit": sub,
        "title": (d.get("title") or "").replace("\n", " "),
        "text": (text or "").replace("\r", " ").replace("\n", " ")[:4000],
        "score": d.get("score"),
        "num_comments": d.get("num_comments") if kind == "post" else "",
        "link_id": d.get("link_id", "") if kind == "comment" else "",
        "permalink": link,
        "source": source,
        "query": q,
    }


def main():
    global RAW_DIR, REFRESH_AFTER
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", default="2025-03-01")
    ap.add_argument("--end", default=(dt.date.today() + dt.timedelta(days=1)).isoformat(), help="exclusive")
    ap.add_argument("--out", default="data/figs_reddit.csv")
    ap.add_argument("--raw-dir", default=RAW_DIR)
    ap.add_argument("--source", choices=["arctic", "pullpush", "both"], default="arctic")
    ap.add_argument("--reddit", action="store_true", help="also Reddit search.json (recent posts only)")
    ap.add_argument("--no-comments", action="store_true", help="skip comment search (faster)")
    ap.add_argument("--competitors", action="store_true", help="also pull competitor terms (share of voice)")
    ap.add_argument("--competitor-top-subs", type=int, default=8, help="competitor posts only in the N subs with most FIGS posts")
    ap.add_argument("--stop-after-stage1", action="store_true", help="stop after FIGS posts + volume (skip comment and competitor stages)")
    ap.add_argument("--skip-post-only", action="store_true", help="skip 'wearfigs' (rarely adds anything)")
    ap.add_argument("--competitor-posts-only", action="store_true", help="competitor terms: posts only (much faster)")
    ap.add_argument("--volume", action="store_true", help="pull each subreddit's monthly total volume")
    ap.add_argument("--brand-subs", nargs="*", default=None, help="override BRAND_SUBS")
    ap.add_argument("--subs", nargs="*", default=None, help="override SUBREDDITS (e.g. for a test run)")
    ap.add_argument("--check-subs", nargs="*", default=None,
                    help="only print what these subreddits are (default: brand-sub candidates)")
    ap.add_argument("--refresh-after", default=None, help="re-fetch cached windows ending after YYYY-MM-DD")
    a = ap.parse_args()
    RAW_DIR = a.raw_dir
    REFRESH_AFTER = to_ts(a.refresh_after) if a.refresh_after else None

    if a.check_subs is not None:
        check_subs(a.check_subs or BRAND_SUB_CANDIDATES)
        return

    start, end = to_ts(a.start), to_ts(a.end)
    subs = a.subs or SUBREDDITS
    brand_subs = BRAND_SUBS if a.brand_subs is None else a.brand_subs
    sources = ["arctic", "pullpush"] if a.source == "both" else [a.source]
    queries = FIGS_QUERIES + (COMPETITOR_QUERIES if a.competitors else [])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)

    seen, rows = {}, []

    def add(batch):
        n = 0
        for r in batch:
            if not r["id"] or not (start <= r["created_utc"] < end):
                continue
            k = (r["kind"], r["id"])
            if k in seen:                                   # keep one row; remember every source/query
                prev = seen[k]
                for col in ("source", "query"):
                    if r[col] and r[col] not in prev[col].split("|"):
                        prev[col] = (prev[col] + "|" + r[col]).strip("|")
                continue
            seen[k] = r
            rows.append(r)
            n += 1
        return n

    for sub in brand_subs:
        for src in sources:
            n_p = add(search(src, "post", sub, None, start, end))
            n_c = 0 if a.no_comments else add(search(src, "comment", sub, None, start, end))
            print(f"r/{sub:22s} {src:8s} full history          posts +{n_p:4d}  comments +{n_c:5d}")
        if a.reddit:
            print(f"r/{sub:22s} reddit   /new                 posts +{add(reddit_new(sub)):4d}")

    def write_outputs(stage):
        rows.sort(key=lambda r: r["created_utc"])
        cols = list(norm("post", {}, "", "").keys())
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        cov = {}
        for r in rows:
            for s_ in r["source"].split("|"):
                key = (r["month"], s_, r["kind"])
                cov[key] = cov.get(key, 0) + 1
        with open(base + "_coverage.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["month", "source", "kind", "rows"])
            for k in sorted(cov):
                w.writerow([*k, cov[k]])
        with open(base + "_progress.txt", "w") as f:
            f.write(f"{stage}\n{len(rows)} rows\n")
        print(f"checkpoint [{stage}]: wrote {len(rows)} rows to {a.out}", flush=True)

    base = os.path.splitext(a.out)[0]
    write_outputs("brand subs done")

    # Arctic Shift allows roughly one request a minute from a shared cloud address, so the order is
    # by value: FIGS posts everywhere -> FIGS comments (small subs) -> competitor posts in the subs
    # with the most FIGS talk -> FIGS comments in the heavy subs.
    figs_q = [q for q in FIGS_QUERIES if q not in POST_ONLY_QUERIES] if a.skip_post_only else FIGS_QUERIES
    comp_q = COMPETITOR_QUERIES if a.competitors else []
    sub_posts = {}

    # Stage 1: FIGS posts for every subreddit
    for sub in subs:
        for src in sources:
            for q in figs_q:
                n_p = add(search(src, "post", sub, q, start, end))
                sub_posts[sub] = sub_posts.get(sub, 0) + n_p
                print(f"r/{sub:22s} {src:8s} q={q:20s} posts +{n_p:4d}", flush=True)
        if a.reddit:
            print(f"r/{sub:22s} reddit   search               posts +{add(reddit_search(sub, 'figs')):4d}")
    if a.volume:
        vol = []
        for sub in subs + brand_subs:
            vol += sub_volume(sub, start, end)
        with open(base + "_sub_volume.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["subreddit", "month", "kind", "count"])
            w.writeheader()
            w.writerows(vol)
        print(f"wrote {len(vol)} subreddit-month volume rows", flush=True)
    write_outputs("stage 1 done: FIGS posts, all subs")
    if a.stop_after_stage1:
        print("stopping after stage 1 (--stop-after-stage1)", flush=True)
        return

    heavy = [x for x in HEAVY_COMMENT_SUBS if x in subs]

    def figs_comments(sub_list):
        for sub in sub_list:
            for src in sources:
                for q in FIGS_QUERIES:
                    if q in POST_ONLY_QUERIES:
                        continue
                    n_c = add(search(src, "comment", sub, q, start, end))
                    print(f"r/{sub:22s} {src:8s} q={q:20s} comments +{n_c:5d}", flush=True)

    # Stage 2: FIGS comments, light subs (most FIGS posts first)
    if not a.no_comments:
        light = sorted([x for x in subs if x not in heavy], key=lambda x: -sub_posts.get(x, 0))
        figs_comments(light)
        write_outputs("stage 2 done: FIGS comments in all but " + ", ".join(heavy))

    # Stage 3: competitor posts in the subs with the most FIGS posts
    if comp_q:
        top = sorted(subs, key=lambda x: -sub_posts.get(x, 0))[:a.competitor_top_subs]
        for sub in top:
            for src in sources:
                for q in comp_q:
                    n_p = add(search(src, "post", sub, q, start, end))
                    print(f"r/{sub:22s} {src:8s} q={q:20s} posts +{n_p:4d}", flush=True)
        write_outputs("stage 3 done: competitor posts in " + ", ".join(top))

    # Stage 4: FIGS comments in the heavy subs
    if not a.no_comments:
        for sub in heavy:
            figs_comments([sub])
            write_outputs(f"stage 4: FIGS comments done through r/{sub}")
    write_outputs("complete")

    # month-by-month count so coverage gaps are obvious
    by = {}
    for r in rows:
        by.setdefault(r["month"], [0, 0])[0 if r["kind"] == "post" else 1] += 1
    print("\nmonth     posts  comments")
    for m in sorted(by):
        print(f"{m}  {by[m][0]:5d}  {by[m][1]:8d}")
    print(f"\nwrote {len(rows)} rows to {a.out}  (requests: {STATS})")
    with open(base + "_failed.txt", "w") as f:
        f.write("\n".join(FAILED) + ("\n" if FAILED else ""))
    if STATS["failed"]:
        print(f"WARNING: {STATS['failed']} requests failed; re-run to retry (cached ones are skipped)",
              file=sys.stderr)


if __name__ == "__main__":
    main()

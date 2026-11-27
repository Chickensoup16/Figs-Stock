#!/usr/bin/env python3
"""
Analyse the CSV written by pull_figs_reddit.py. Writes tables, two charts and a numbers-only
findings file into --outdir. The narrative write-up (WRITEUP.md) is written by hand from these.

    pip install pandas matplotlib vaderSentiment
    python3 analyze_figs.py --csv data/figs_reddit.csv --outdir output

Periods (from the brief):
    baseline   2025-03 .. 2025-08
    inflection 2025-09 .. 2025-12   (shaded in charts)
    after      2026-01 .. latest

Outputs (all in --outdir):
    monthly_counts.csv           FIGS posts/comments per month, plus per-1k-volume if available
    monthly_by_subreddit.csv     FIGS mentions per subreddit per month
    share_of_voice.csv           monthly mentions + share for FIGS and each competitor
    themes_monthly.csv           monthly count and % of FIGS mentions for each hypothesis group
    themes_period.csv            theme share by period (baseline / inflection / after)
    distinctive_terms.csv        log-odds (informative Dirichlet prior) inflection vs baseline
    sentiment_monthly.csv        VADER compound mean, % positive, % negative
    top_posts_by_month.csv       top 10 upvoted FIGS posts per month, Aug 2025 - Jan 2026
    quote_candidates.csv         top-scored inflection-month snippets per theme (to curate)
    coverage_by_month.csv        rows per month and source, with a low-coverage flag
    fruit_check.csv              rows dropped as the fruit, for a manual look
    findings.md                  all the headline numbers in one place
    chart_monthly_volume.png
    chart_theme_mix.png
"""
import argparse
import math
import os
import re
from collections import Counter

import pandas as pd

BASELINE = ("2025-03", "2025-08")
INFLECT = ("2025-09", "2025-12")
AFTER_START = "2026-01"
TOP_MONTHS = ("2025-08", "2026-01")

FIGS_RE = re.compile(r"\b(?:wear\s?figs|figs\s?pro|figspro|figs)\b|\bfigs?'s\b|\bfigs\.com\b", re.I)
# Fruit / food context: these rows are dropped (and written to fruit_check.csv for a look).
FRUIT_RE = re.compile(
    r"\b(?:fig (?:tree|jam|leaf|leaves|newton|preserves)|figs? (?:tree|trees|jam|and (?:goat|brie|prosciutto|honey)|"
    r"newtons?)|dried figs?|fresh figs?|fig jam|figs? (?:are|were) (?:ripe|delicious|in season)|eat(?:ing)? figs?|"
    r"wasps?|prosciutto|fig cookies)\b", re.I)
# Words that say a "figs" mention really is the brand; a fruit-looking row with these is kept.
SCRUB_RE = re.compile(r"\b(?:scrubs?|joggers?|pants?|top|tops|uniform|zamora|catarina|casma|yola|isabel|leon|"
                      r"axim|kade|livingston|figspro|shift|clinical|nurse|nursing|hospital|size|sizing)\b", re.I)

BRANDS = {
    "FIGS": FIGS_RE,
    "Fabletics": re.compile(r"\bfabletics\b", re.I),
    "Mandala": re.compile(r"\bmandala\b", re.I),
    "Jaanuu": re.compile(r"\bjaa?nuu?\b", re.I),
    "Cherokee": re.compile(r"\bcherokee\b", re.I),
    "Barco / Grey's": re.compile(r"\bbarco\b|\bgrey'?s anatomy (?:scrubs?|stretch|spandex|edge|classic|brand)\b|"
                                 r"\bgrey'?s anatomy\b(?=[^.]{0,40}\bscrubs?\b)", re.I),
    "Dickies": re.compile(r"\bdickies\b", re.I),
    "Uniform Advantage": re.compile(r"\buniform advantage\b|\bUA scrubs\b", re.I),
    "Lululemon": re.compile(r"\blulu(?:lemon)?s?\b", re.I),
    "Healing Hands": re.compile(r"\bhealing hands\b", re.I),
    "Medelita": re.compile(r"\bmedelita\b", re.I),
}

THEMES = {
    "Wide-leg / flare / bootcut": r"\bwide[- ]?leg|\bflare[ds]?\b|\bboot ?cut|\bstraight[- ]leg|\bisabel\b",
    "Color / drop / limited": r"\bcolou?rs?\b|\bcolou?rways?\b|\blimited(?: edition)?\b|\bdrops?\b|\bnew release|"
                              r"\bseasonal\b|\bcollection\b|\bcollab",
    "Named styles": r"\b(?:zamora|catarina|casma|yola|isabel|leon|axim|kade|livingston|figs ?pro|figspro)\b",
    "The Pitt / Noah Wyle / Emmys": r"\bthe pitt\b|\bnoah wyle\b|\bemmys?\b|\bdr\.? robby\b|\bgrey'?s anatomy\b|"
                                    r"\bcelebrit|\bon (?:tv|the show)\b",
    "Breast cancer campaign": r"\bbreast cancer\b|\bpink (?:scrubs|collection|ribbon)\b|\bawareness\b",
    "Sale / discount / code": r"\bsales?\b|\bdiscounts?\b|\bpromo\b|\bcodes?\b|\bcoupons?\b|\bblack friday\b|"
                              r"\b\d{2}% off\b|\bwait for (?:a|the) sale\b|\bon sale\b|\bclearance\b|\bdeals?\b",
    "Price / expensive": r"\bexpensive\b|\boverpriced\b|\bpricey\b|\bworth (?:it|the (?:money|price))\b|\$\d+",
    "New buyer / switched / new grad": r"\bfirst (?:pair|set|figs)\b|\bfinally (?:tried|bought|caved|got)\b|"
                                       r"\bswitch(?:ed|ing)? (?:to|from)\b|\bnew grad\b|\bnursing student\b|"
                                       r"\bstarting (?:clinicals|my first)\b|\bgift(?:ed)?\b",
    "Sizing / quality / returns": r"\bsiz(?:e|es|ing)\b|\bfit(?:s|ting)?\b|\bpill(?:ing|ed|s)?\b|\bfad(?:e|ed|ing)\b|"
                                  r"\bshrink|\bshrank\b|\breturn(?:s|ed)?\b|\bexchange\b|\bquality\b|\bseams?\b|"
                                  r"\bholes?\b|\bripped\b|\bfell apart\b|\bcheap(?:ly)? made\b|\bthin\b",
    "Men's": r"\bmen'?s\b|\bmale nurse\b|\bguys?\b|\bhusband\b|\bboyfriend\b|\bfor men\b",
    "Physician / resident / MD": r"\bphysicians?\b|\bresidents?\b|\battendings?\b|\bdoctors?\b|\bsurgeons?\b|"
                                 r"\binterns?\b|\bmd\b|\bdo\b(?= student)|\bmed school\b",
}
THEMES = {k: re.compile(v, re.I) for k, v in THEMES.items()}

STOP = set("""a about above after again against all am an and any are aren't as at be because been before being
below between both but by can can't cannot could couldn't did didn't do does doesn't doing don't down during each
few for from further had hadn't has hasn't have haven't having he he'd he'll he's her here here's hers herself him
himself his how how's i i'd i'll i'm i've if in into is isn't it it's its itself let's me more most mustn't my myself
no nor not of off on once only or other ought our ours ourselves out over own same shan't she she'd she'll she's
should shouldn't so some such than that that's the their theirs them themselves then there there's these they
they'd they'll they're they've this those through to too under until up very was wasn't we we'd we'll we're we've
were weren't what what's when when's where where's which while who who's whom why why's with won't would wouldn't
you you'd you'll you're you've your yours yourself yourselves just like get got also really one would much im dont
its ive thats youre will even still lot lots can go going know think want make people use used way thing things
https http www com reddit amp gt lt x200b""".split())
TOKEN_RE = re.compile(r"[a-z][a-z'\-]{1,}")
COLORS = {"s1": "#257de0", "s2": "#f47230", "text": "#191919", "muted": "#666666", "grid": "#e6e6e6",
          "shade": "#f2f2f2"}


def period(m):
    if BASELINE[0] <= m <= BASELINE[1]:
        return "baseline (Mar-Aug 25)"
    if INFLECT[0] <= m <= INFLECT[1]:
        return "inflection (Sep-Dec 25)"
    if m >= AFTER_START:
        return "after (Jan 26-)"
    return "other"


PERIODS = ["baseline (Mar-Aug 25)", "inflection (Sep-Dec 25)", "after (Jan 26-)"]


def load(path, brand_subs):
    df = pd.read_csv(path, dtype={"id": str, "month": str}, keep_default_na=False)
    df["score"] = pd.to_numeric(df["score"], errors="coerce").fillna(0).astype(int)
    df["body"] = (df["title"].astype(str) + " " + df["text"].astype(str)).str.strip()
    df = df[~df["text"].isin(["[deleted]", "[removed]"]) | (df["title"] != "")]
    df["brand_sub"] = df["subreddit"].str.lower().isin([s.lower() for s in brand_subs])
    for b, rx in BRANDS.items():
        df["m_" + b] = df["body"].str.contains(rx)
    fruit = df["body"].str.contains(FRUIT_RE) & ~df["body"].str.contains(SCRUB_RE) & ~df["brand_sub"]
    df["is_fruit"] = fruit
    df["is_figs"] = (df["m_FIGS"] | df["brand_sub"]) & ~fruit
    df["period"] = df["month"].map(period)
    return df


def all_months(df):
    lo, hi = df["month"].min(), df["month"].max()
    return [p.strftime("%Y-%m") for p in pd.period_range(lo, hi, freq="M")]


def coverage(df, months):
    c = df.groupby(["month", "source"]).size().unstack(fill_value=0).reindex(months, fill_value=0)
    tot = df.groupby("month").size().reindex(months, fill_value=0)
    c["total"] = tot
    med = tot.rolling(6, min_periods=3).median().shift(1)
    c["flag_low"] = (tot < 0.5 * med).fillna(False)
    return c


def monthly_counts(f, months, vol):
    t = f.groupby(["month", "kind"]).size().unstack(fill_value=0).reindex(months, fill_value=0)
    for k in ("post", "comment"):
        if k not in t:
            t[k] = 0
    t = t[["post", "comment"]].rename(columns={"post": "posts", "comment": "comments"})
    t["total"] = t.sum(axis=1)
    t["inflection_window"] = [INFLECT[0] <= m <= INFLECT[1] for m in t.index]
    if vol is not None and len(vol):
        v = vol.pivot_table(index="month", columns="kind", values="count", aggfunc="sum").reindex(months)
        t["all_sub_posts"] = v.get("posts")
        t["all_sub_comments"] = v.get("comments")
        t["figs_per_1k_posts"] = 1000 * t["posts"] / t["all_sub_posts"]
        t["figs_per_10k_comments"] = 10000 * t["comments"] / t["all_sub_comments"]
    return t


def log_odds(a_texts, b_texts, min_count=5, top=40):
    """Monroe, Colaresi & Quinn (2008) log-odds with an informative Dirichlet prior.
    Positive z = more characteristic of a (inflection) than b (baseline)."""
    def grams(texts):
        c = Counter()
        for t in texts:
            toks = [w.strip("'-") for w in TOKEN_RE.findall(t.lower())]
            toks = [w for w in toks if w and w not in STOP and len(w) > 2]
            c.update(toks)
            c.update(" ".join(p) for p in zip(toks, toks[1:]))
        return c
    ca, cb = grams(a_texts), grams(b_texts)
    prior = ca + cb
    na, nb, n0 = sum(ca.values()), sum(cb.values()), sum(prior.values())
    if not na or not nb:
        return pd.DataFrame(columns=["term", "z", "count_inflection", "count_baseline"])
    out = []
    for w, a0 in prior.items():
        if a0 < min_count:
            continue
        ya, yb = ca[w], cb[w]
        la = math.log((ya + a0) / (na + n0 - ya - a0))
        lb = math.log((yb + a0) / (nb + n0 - yb - a0))
        var = 1 / (ya + a0) + 1 / (yb + a0)
        out.append((w, (la - lb) / math.sqrt(var), ya, yb))
    d = pd.DataFrame(out, columns=["term", "z", "count_inflection", "count_baseline"]).sort_values("z")
    return pd.concat([d.tail(top).iloc[::-1].assign(direction="more in Sep-Dec 25"),
                      d.head(top).assign(direction="more in Mar-Aug 25")])


def sentiment(f):
    try:
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
        sia = SentimentIntensityAnalyzer()
        score = lambda t: sia.polarity_scores(t[:2000])["compound"]
        method = "VADER"
    except ImportError:                                     # tiny fallback lexicon
        pos = set("love loves great comfy comfortable soft best obsessed favorite worth amazing perfect cute".split())
        neg = set("hate worst pilling pilled cheap overpriced ripped shrunk faded awful terrible disappointed".split())
        def score(t):
            w = TOKEN_RE.findall(t.lower())
            p, n = sum(x in pos for x in w), sum(x in neg for x in w)
            return 0.0 if p + n == 0 else (p - n) / (p + n)
        method = "lexicon"
    s = f.assign(compound=f["body"].map(score))
    g = s.groupby("month")["compound"]
    out = pd.DataFrame({"n": g.size(), "mean_compound": g.mean().round(3),
                        "pct_positive": g.apply(lambda x: round(100 * (x >= 0.05).mean(), 1)),
                        "pct_negative": g.apply(lambda x: round(100 * (x <= -0.05).mean(), 1))})
    return out, method, s


def snippet(text, rx, width=260):
    m = rx.search(text)
    if not m:
        return text[:width]
    a = max(0, m.start() - width // 2)
    return ("..." if a else "") + text[a:a + width].strip() + ("..." if a + width < len(text) else "")


def chart_volume(t, path, normalized):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    months = list(t.index)
    x = range(len(months))
    fig, ax = plt.subplots(figsize=(11, 4.6), dpi=150)
    i0 = months.index(INFLECT[0]) if INFLECT[0] in months else None
    i1 = months.index(INFLECT[1]) if INFLECT[1] in months else None
    if i0 is not None and i1 is not None:
        ax.axvspan(i0 - 0.5, i1 + 0.5, color=COLORS["shade"], zorder=0)
        ax.text((i0 + i1) / 2, 1.0, "Sep-Dec 2025 inflection", transform=ax.get_xaxis_transform(),
                ha="center", va="bottom", fontsize=9, color=COLORS["muted"])
    if normalized:
        y = t["figs_per_10k_comments"]
        ax.plot(x, y, color=COLORS["s1"], lw=2, marker="o", ms=4, label="FIGS comments per 10k sub comments")
        ax.set_ylabel("per 10k comments in the same subreddits", color=COLORS["muted"])
        title = "FIGS mentions in clinician subreddits, per 10k comments"
    else:
        ax.bar(x, t["comments"], color=COLORS["s1"], width=0.7, label="comments", zorder=2)
        ax.bar(x, t["posts"], bottom=t["comments"], color=COLORS["s2"], width=0.7, label="posts", zorder=2,
               edgecolor="white", linewidth=1)
        ax.set_ylabel("posts + comments mentioning FIGS", color=COLORS["muted"])
        title = "Reddit posts and comments mentioning FIGS, by month"
    ax.set_title(title, loc="left", fontsize=12, color=COLORS["text"])
    ax.set_xticks(list(x))
    ax.set_xticklabels([pd.Period(m).strftime("%b\n%y") if i % 2 == 0 else "" for i, m in enumerate(months)],
                       fontsize=8, color=COLORS["muted"])
    ax.grid(axis="y", color=COLORS["grid"], lw=0.8, zorder=1)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", colors=COLORS["muted"], length=0)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_themes(tp, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    tp = tp[[c for c in PERIODS[:2] if c in tp.columns]].sort_values(PERIODS[1] if PERIODS[1] in tp else PERIODS[0])
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(tp) + 1.4), dpi=150)
    y = range(len(tp))
    h = 0.38
    for j, (col, colr) in enumerate(zip(tp.columns, (COLORS["s1"], COLORS["s2"]))):
        vals = tp[col].values
        ax.barh([i + (0.5 - j) * h for i in y], vals, height=h - 0.04, color=colr, label=col, zorder=2)
        for i, v in zip(y, vals):
            ax.text(v + 0.3, i + (0.5 - j) * h, f"{v:.1f}%", va="center", fontsize=7.5, color=COLORS["muted"])
    ax.set_yticks(list(y))
    ax.set_yticklabels(tp.index, fontsize=9, color=COLORS["text"])
    ax.set_xlabel("% of FIGS posts+comments mentioning the theme", color=COLORS["muted"], fontsize=9)
    ax.set_title("Theme mix: baseline vs inflection", loc="left", fontsize=12, color=COLORS["text"])
    ax.grid(axis="x", color=COLORS["grid"], lw=0.8, zorder=1)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=COLORS["muted"], length=0)
    ax.legend(frameon=False, loc="lower right", fontsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="data/figs_reddit.csv")
    ap.add_argument("--volume", default=None, help="default: <csv>_sub_volume.csv if it exists")
    ap.add_argument("--outdir", default="output")
    ap.add_argument("--brand-subs", nargs="*", default=None)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    o = lambda n: os.path.join(a.outdir, n)

    if a.brand_subs is None:
        try:
            from pull_figs_reddit import BRAND_SUBS as brand_subs
        except ImportError:
            brand_subs = []
    else:
        brand_subs = a.brand_subs

    df = load(a.csv, brand_subs)
    months = all_months(df)
    volp = a.volume or os.path.splitext(a.csv)[0] + "_sub_volume.csv"
    vol = pd.read_csv(volp, dtype={"month": str}) if os.path.exists(volp) else None
    if vol is not None:
        vol = vol[vol["subreddit"].str.lower().isin(df.loc[~df["brand_sub"], "subreddit"].str.lower().unique())]

    df[df["is_fruit"]][["month", "subreddit", "kind", "body", "permalink"]].to_csv(o("fruit_check.csv"), index=False)
    cov = coverage(df, months)
    cov.to_csv(o("coverage_by_month.csv"))

    f = df[df["is_figs"]].copy()
    t = monthly_counts(f, months, vol)
    t.to_csv(o("monthly_counts.csv"))
    f.groupby(["subreddit", "month"]).size().unstack(fill_value=0).reindex(columns=months, fill_value=0) \
        .assign(total=lambda x: x.sum(axis=1)).sort_values("total", ascending=False).to_csv(o("monthly_by_subreddit.csv"))

    # share of voice (clinician subs only; the brand sub would inflate FIGS by construction)
    nb = df[~df["brand_sub"] & ~df["is_fruit"]]
    sov = pd.DataFrame({b: nb.groupby("month")["m_" + b].sum() for b in BRANDS}).reindex(months, fill_value=0)
    share = sov.div(sov.sum(axis=1).replace(0, pd.NA), axis=0).mul(100).round(1)
    pd.concat([sov.add_suffix(" n"), share.add_suffix(" %")], axis=1).to_csv(o("share_of_voice.csv"))
    sov_period = sov.groupby(sov.index.map(period)).sum().reindex(PERIODS)
    sov_period_share = sov_period.div(sov_period.sum(axis=1), axis=0).mul(100).round(1)

    for th, rx in THEMES.items():
        f["t_" + th] = f["body"].str.contains(rx)
    tcols = ["t_" + th for th in THEMES]
    tm = f.groupby("month")[tcols].sum().reindex(months, fill_value=0)
    tm.columns = list(THEMES)
    n_m = f.groupby("month").size().reindex(months, fill_value=0)
    pd.concat([tm.add_suffix(" n"), tm.div(n_m.replace(0, pd.NA), axis=0).mul(100).round(1).add_suffix(" %"),
               n_m.rename("figs_rows")], axis=1).to_csv(o("themes_monthly.csv"))
    tp = (f.groupby("period")[tcols].mean().mul(100).round(1).T.reindex(columns=PERIODS))
    tp.index = list(THEMES)
    tp.to_csv(o("themes_period.csv"))

    base = f[f["period"] == PERIODS[0]]["body"].tolist()
    infl = f[f["period"] == PERIODS[1]]["body"].tolist()
    lo = log_odds(infl, base)
    lo.to_csv(o("distinctive_terms.csv"), index=False)

    sm, method, fs = sentiment(f)
    sm.reindex(months).to_csv(o("sentiment_monthly.csv"))

    posts = f[(f["kind"] == "post") & (f["month"] >= TOP_MONTHS[0]) & (f["month"] <= TOP_MONTHS[1])]
    top = posts.sort_values("score", ascending=False).groupby("month").head(10) \
        .sort_values(["month", "score"], ascending=[True, False])
    top[["month", "score", "num_comments", "subreddit", "title", "permalink"]].to_csv(o("top_posts_by_month.csv"),
                                                                                     index=False)

    q = []
    fi = fs[fs["period"] == PERIODS[1]]
    for th, rx in THEMES.items():
        # prefer rows that name FIGS explicitly (not just brand-sub rows), fall back to any theme hit
        hit = fi[fi["t_" + th] & fi["m_FIGS"]]
        hit = hit if len(hit) >= 3 else fi[fi["t_" + th]]
        for _, r in hit.sort_values("score", ascending=False).head(5).iterrows():
            q.append({"theme": th, "month": r["month"], "score": r["score"], "subreddit": r["subreddit"],
                      "kind": r["kind"], "sentiment": round(r["compound"], 2),
                      "quote": snippet(r["body"], rx), "permalink": r["permalink"]})
    pd.DataFrame(q).to_csv(o("quote_candidates.csv"), index=False)

    normalized = "figs_per_10k_comments" in t and t["figs_per_10k_comments"].notna().sum() >= 6
    chart_volume(t, o("chart_monthly_volume.png"), normalized=False)
    if normalized:
        chart_volume(t, o("chart_monthly_volume_normalized.png"), normalized=True)
    chart_themes(tp, o("chart_theme_mix.png"))

    # ---- findings.md: the numbers, for the hand-written write-up
    def per_month(p):
        ms = [m for m in months if period(m) == p]
        return t.loc[ms, "total"].mean() if ms else float("nan")
    L = ["# FIGS Reddit: computed findings", "",
         f"Rows pulled: {len(df):,}; rows mentioning FIGS after the fruit filter: {len(f):,} "
         f"({int(df['is_fruit'].sum())} dropped as fruit, see fruit_check.csv). Months: {months[0]} to {months[-1]}.",
         f"Sentiment method: {method}.", "", "## Volume (FIGS posts+comments per month, average)", ""]
    for p in PERIODS:
        L.append(f"- {p}: {per_month(p):.1f}")
    b, i = per_month(PERIODS[0]), per_month(PERIODS[1])
    if b:
        L.append(f"- inflection vs baseline: {100 * (i / b - 1):+.0f}%")
    if normalized:
        nm = t.groupby(t.index.map(period))["figs_per_10k_comments"].mean()
        L.append("- per 10k comments in the same subs: " + ", ".join(f"{p} {nm.get(p, float('nan')):.2f}" for p in PERIODS))
    L += ["", "## Coverage (months flagged as < 50% of trailing 6-month median)", ""]
    flagged = cov.index[cov["flag_low"]].tolist()
    L.append(", ".join(flagged) if flagged else "none flagged")
    L += ["", "## Share of voice by period (% of brand mentions, clinician subs)", "",
          sov_period_share.T.to_markdown() if hasattr(pd.DataFrame, "to_markdown") and _has_tabulate() else
          sov_period_share.T.to_string(), "",
          "## Theme share by period (% of FIGS rows)", "",
          tp.to_markdown() if _has_tabulate() else tp.to_string(), "",
          "## Distinctive terms, Sep-Dec 25 vs Mar-Aug 25 (log-odds z, top 25 each way)", ""]
    for d in ("more in Sep-Dec 25", "more in Mar-Aug 25"):
        x = lo[lo["direction"] == d].head(25)
        L.append(f"- {d}: " + ", ".join(f"{r.term} ({r.z:.1f})" for r in x.itertuples()))
    L += ["", "## Sentiment by period", ""]
    sp = fs.groupby("period")["compound"].agg(["size", "mean"]).reindex(PERIODS)
    for p, r in sp.iterrows():
        L.append(f"- {p}: n={r['size']:.0f}, mean compound {r['mean']:.3f}")
    with open(o("findings.md"), "w") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))


def _has_tabulate():
    try:
        import tabulate  # noqa: F401
        return True
    except ImportError:
        return False


if __name__ == "__main__":
    main()

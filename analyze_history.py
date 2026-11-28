#!/usr/bin/env python3
"""
2022-2026 history: is the Sep-Dec 2025 rise unusual once you compare it with prior years?

    python3 analyze_history.py            # reads the CSVs below, writes output/history_*

Inputs
    data/figs_reddit_2022.csv       Jan 2022 - Feb 2025, r/Figsscrubs in full
    data/figs_reddit_2022_clin.csv  Jan 2022 - Feb 2025, FIGS posts in the clinician subs whose pull finished
    data/figs_reddit.csv            Mar 2025 - Nov 2026, everything
Clinician comparisons use only the subs present in both periods (CLIN_SUBS_DONE), so the series is like-for-like.

Outputs (output/)
    history_monthly.csv          brand-sub posts/comments and clinician FIGS posts per month, 2022-01 on
    history_seasonality.csv      per year: Mar-Aug vs Sep-Dec monthly averages, step-up %, and YoY growth
    history_black_friday.csv     per year, Nov 15 - Dec 5: rows, % sale talk, discount % quoted, sentiment
    history_bf_quotes.csv        top-scored sale-related rows in each Black Friday window
    history_themes_by_year.csv   theme share of r/Figsscrubs rows by year
    chart_history.png            long-run volume + YoY growth by period
    chart_black_friday.png       sale talk and quoted discount by Black Friday
"""
import os
import re

import pandas as pd

import analyze_figs as A

OUT = "output"
FILES = ["data/figs_reddit_2022.csv", "data/figs_reddit_2022_clin.csv", "data/figs_reddit.csv"]
CLIN_SUBS_DONE = ["nursing", "StudentNurse", "NewToNursing", "nursepractitioner", "CRNA", "Nurses", "medicine",
                  "Residency", "medicalschool", "emergencymedicine", "FamilyMedicine", "anesthesiology",
                  "physicianassistant"]
YEARS = [2022, 2023, 2024, 2025, 2026]
PCT_RE = re.compile(r"\b(\d{2})\s?%(?!\s*(?:cotton|poly|spandex|rayon|stretch|of (?:the|my|people|nurses)))", re.I)


def load_all():
    parts = [A.load(p, ["Figsscrubs"]) for p in FILES if os.path.exists(p)]
    df = pd.concat(parts, ignore_index=True).drop_duplicates(["kind", "id"])
    df = df[df["is_figs"]].copy()
    df["year"] = df["month"].str[:4].astype(int)
    clin = df[~df["brand_sub"]]
    df = pd.concat([df[df["brand_sub"]], clin[clin["subreddit"].isin(CLIN_SUBS_DONE) & (clin["kind"] == "post")]])
    return df


def seasonality(m, col, label):
    rows = []
    for y in YEARS:
        ma = m.loc[f"{y}-03":f"{y}-08", col]
        sd = m.loc[f"{y}-09":f"{y}-12", col]
        if len(ma) < 6:
            continue
        r = {"year": y, "series": label, "mar_aug_avg": ma.mean(),
             "sep_dec_avg": sd.mean() if len(sd) == 4 else None}
        r["sep_dec_vs_mar_aug_pct"] = 100 * (r["sep_dec_avg"] / r["mar_aug_avg"] - 1) if r["sep_dec_avg"] else None
        rows.append(r)
    s = pd.DataFrame(rows)
    s["mar_aug_yoy_pct"] = 100 * s["mar_aug_avg"].pct_change()
    s["sep_dec_yoy_pct"] = 100 * s["sep_dec_avg"].pct_change()
    return s.round(1)


def black_friday(b):
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    sia = SentimentIntensityAnalyzer()
    sale_rx = A.THEMES["Sale / discount / code"]
    rows, quotes = [], []
    for y in YEARS[:-1] + [2026]:
        w = b[(b["date"] >= f"{y}-11-15") & (b["date"] <= f"{y}-12-05")]
        if not len(w) or (y == 2026 and w["date"].max() < f"{y}-12-01"):
            continue                                          # 2026 window not finished yet
        s = w[w["body"].str.contains(sale_rx)]
        pcts = [int(p) for t in s["body"] for p in PCT_RE.findall(t) if 10 <= int(p) <= 70]
        comp = s["body"].map(lambda t: sia.polarity_scores(t[:2000])["compound"])
        rows.append({"year": y, "rows": len(w), "sale_rows": len(s), "pct_sale": round(100 * len(s) / len(w), 1),
                     "discount_mentions": len(pcts),
                     "median_discount_quoted": pd.Series(pcts).median() if pcts else None,
                     "most_common_discount": pd.Series(pcts).mode().iloc[0] if pcts else None,
                     "sale_rows_mean_sentiment": round(comp.mean(), 3),
                     "sale_rows_pct_negative": round(100 * (comp <= -0.05).mean(), 1)})
        for _, r in s.sort_values("score", ascending=False).head(8).iterrows():
            quotes.append({"year": y, "date": r["date"], "kind": r["kind"], "score": r["score"],
                           "snippet": A.snippet(r["body"], sale_rx, 320),
                           "permalink": r["permalink"] if r["permalink"].startswith("http") else "https://www.reddit.com" + r["permalink"]})
    return pd.DataFrame(rows), pd.DataFrame(quotes)


def chart_history(m, seas, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    C = A.COLORS
    months = list(m.index)
    x = range(len(months))
    fig, axes = plt.subplots(3, 1, figsize=(11, 10), dpi=150, gridspec_kw={"height_ratios": [3, 2, 2.2]})
    for ax, col, ttl in [(axes[0], "brand_total", "r/Figsscrubs: posts + comments per month"),
                         (axes[1], "clinician_posts", "13 clinician subreddits: posts mentioning FIGS per month")]:
        for y in YEARS:
            if f"{y}-09" in months:
                i0 = months.index(f"{y}-09")
                i1 = months.index(f"{y}-12") if f"{y}-12" in months else len(months) - 1
                ax.axvspan(i0 - 0.5, i1 + 0.5, color=C["shade"], zorder=0)
        ax.bar(x, m[col], color=C["s1"], width=0.75, zorder=2)
        ax.set_title(ttl, loc="left", fontsize=11, color=C["text"])
        A._style(ax)
        ax.set_xlim(-0.6, len(months) - 0.4)
        ax.set_xticks([i for i, mm in enumerate(months) if mm.endswith("-01")])
        ax.set_xticklabels([mm[:4] for mm in months if mm.endswith("-01")], fontsize=8.5, color=C["muted"])
    axes[0].text(0.01, 0.92, "shaded: Sep-Dec each year   |   Nov 2026 is a partial month",
                 transform=axes[0].transAxes, fontsize=8, color=C["muted"])
    ax = axes[2]
    s = seas[seas["series"] == "r/Figsscrubs posts"].dropna(subset=["mar_aug_yoy_pct"])
    xs = range(len(s))
    w = 0.36
    ax.bar([i - w / 2 for i in xs], s["mar_aug_yoy_pct"], w - 0.03, color=C["s1"], label="Mar-Aug, YoY growth",
           zorder=2)
    ax.bar([i + w / 2 for i in xs], s["sep_dec_yoy_pct"].fillna(0), w - 0.03, color=C["s2"],
           label="Sep-Dec, YoY growth", zorder=2)
    for i, (a_, b_) in enumerate(zip(s["mar_aug_yoy_pct"], s["sep_dec_yoy_pct"])):
        ax.text(i - w / 2, a_ + 2, f"{a_:+.0f}%", ha="center", fontsize=8, color=C["text"])
        if pd.notna(b_):
            ax.text(i + w / 2, b_ + 2, f"{b_:+.0f}%", ha="center", fontsize=8, color=C["text"])
    ax.set_xticks(list(xs))
    ax.set_xticklabels(s["year"].astype(str), fontsize=9, color=C["muted"])
    ax.set_title("r/Figsscrubs posts: year-over-year growth, first half vs Sep-Dec", loc="left", fontsize=11,
                 color=C["text"])
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    A._style(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_bf(bf, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    C = A.COLORS
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), dpi=150)
    yrs = bf["year"].astype(str)
    for ax, col, ttl, fmt in [(axes[0], "pct_sale", "% of r/Figsscrubs rows that talk about the sale", "{:.0f}%"),
                              (axes[1], "median_discount_quoted", "Median discount % quoted in sale talk",
                               "{:.0f}%")]:
        ax.bar(yrs, bf[col], color=C["s1"], width=0.55, zorder=2)
        for i, v in enumerate(bf[col]):
            if pd.notna(v):
                ax.text(i, v * 1.02, fmt.format(v), ha="center", fontsize=9, color=C["text"])
        ax.set_title(ttl, loc="left", fontsize=10.5, color=C["text"])
        A._style(ax)
        ax.tick_params(axis="x", colors=C["muted"], length=0)
    fig.suptitle("Black Friday window (Nov 15 - Dec 5) each year", x=0.01, ha="left", fontsize=12, color=C["text"])
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    df = load_all()
    b, c = df[df["brand_sub"]], df[~df["brand_sub"]]
    months = A.all_months(df)
    m = pd.DataFrame(index=months)
    bc = b.groupby(["month", "kind"]).size().unstack(fill_value=0).reindex(months, fill_value=0)
    m["brand_posts"], m["brand_comments"] = bc.get("post", 0), bc.get("comment", 0)
    m["brand_total"] = m["brand_posts"] + m["brand_comments"]
    m["clinician_posts"] = c.groupby("month").size().reindex(months, fill_value=0)
    m.index.name = "month"
    m.to_csv(os.path.join(OUT, "history_monthly.csv"))

    seas = pd.concat([seasonality(m, "brand_posts", "r/Figsscrubs posts"),
                      seasonality(m, "brand_total", "r/Figsscrubs posts+comments"),
                      seasonality(m, "clinician_posts", "clinician FIGS posts (13 subs)")])
    seas.to_csv(os.path.join(OUT, "history_seasonality.csv"), index=False)

    bf, bq = black_friday(b)
    bf.to_csv(os.path.join(OUT, "history_black_friday.csv"), index=False)
    bq.to_csv(os.path.join(OUT, "history_bf_quotes.csv"), index=False)

    th = pd.DataFrame({k: b.groupby("year")["body"].apply(lambda s, rx=rx: round(100 * s.str.contains(rx).mean(), 1))
                       for k, rx in A.THEMES.items()})
    th.insert(0, "n_rows", b.groupby("year").size())
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    sia = SentimentIntensityAnalyzer()
    comp = b["body"].map(lambda t: sia.polarity_scores(t[:2000])["compound"])
    th.insert(1, "mean_sentiment", comp.groupby(b["year"]).mean().round(3))
    th.to_csv(os.path.join(OUT, "history_themes_by_year.csv"))

    chart_history(m, seas, os.path.join(OUT, "chart_history.png"))
    chart_bf(bf, os.path.join(OUT, "chart_black_friday.png"))
    pd.set_option("display.width", 200)
    print(seas.to_string(index=False))
    print(bf.to_string(index=False))
    print(th.to_string())


if __name__ == "__main__":
    main()

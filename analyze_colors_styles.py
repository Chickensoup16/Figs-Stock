#!/usr/bin/env python3
"""
Which FIGS colors and styles are people talking about recently, and how is that shifting?

    python3 analyze_colors_styles.py

Reads the same CSVs as analyze_history.py. Name lists were built by mining r/Figsscrubs for
"<word> blue/pink/green..." phrases and "<Name> jogger/pants/top" phrases, then checked in context
(e.g. "Jordan" is a factory, not a style; "Midnight" and "Jade" were too ambiguous to keep).

Windows (r/Figsscrubs + clinician subs, mostly the former):
    recent      2026-06 .. 2026-11   (Nov 2026 is partial)
    prior       2025-12 .. 2026-05
    year_ago    2025-06 .. 2025-11

Outputs (output/)
    colors_ranked.csv / styles_ranked.csv   per item: rows mentioning it in each window, share of all FIGS rows,
                                            change vs prior, upvotes, demand-signal and complaint mentions, sentiment
    colors_monthly.csv / styles_monthly.csv monthly mentions, last 18 months
    colors_styles_quotes.csv                top-upvoted recent rows for the leading items
    factory_mentions.csv                    "made in Jordan / Vietnam / ..." mentions by window
    chart_colors.png, chart_styles.png
"""
import os
import re

import pandas as pd

import analyze_figs as A
import analyze_history as H

OUT = "output"
WINDOWS = {"recent": ("2026-06", "2026-11"), "prior": ("2025-12", "2026-05"), "year_ago": ("2025-06", "2025-11")}

COLORS = {
    "Espresso": r"espresso", "Caribbean Blue": r"carr?ib+ean", "Royal Blue": r"royal blue",
    "Navy": r"(?<!space )(?<!quiet )(?<!old )\bnavy\b", "Black": r"\bblack\b(?! friday)",
    "Hunter Green": r"hunter green", "Ceil Blue": r"\bc(?:ei|ie)l\b", "Surgical Green": r"surgical green",
    "Dark Harbor": r"dark harbou?r", "Harbor Grey": r"(?<!dark )harbou?r gr[ae]y", "Charcoal": r"charcoal", "Graphite": r"graphite",
    "Burgundy": r"burgundy", "Mauve": r"\bmauve", "Smokey Taupe": r"\btaupe\b", "Matcha": r"\bmatcha\b",
    "Sapphire": r"sapphire", "Cranberry": r"cranberr", "Magenta": r"magenta", "Walnut": r"walnut",
    "Mocha": r"\bmocha\b", "Raspberry": r"raspberr", "Deep Reef": r"deep reef", "Fight Club Pink (BCA 2026)": r"club pink", "F*ing Pink (BCA 2026)": r"\bf\W{0,3}(?:\*|\\\*)?\W{0,2}ing pink|\bf-?ing pink|\bfing pink",
    "Butter Yellow": r"butter yellow", "Sunrise Pink": r"sunrise pink", "Chalk Pink": r"chalk pink",
    "Dusty Blue": r"dusty blue", "Extreme Blue": r"extreme blue", "Winning Blue": r"winning blue",
    "Shocking Pink": r"shocking pink", "Capri Blue": r"capri blue", "Deep Purple": r"deep purple",
    "Optic White": r"optic white", "Pulmonary Pink": r"pulmonary pink", "Winning Red": r"winning red",
    "Pop Red": r"pop red", "Galaxy Blue": r"galaxy blue", "Alps Blue": r"alps blue", "Quiet Navy": r"quiet navy",
    "Space Navy": r"space navy", "Ultra Rose": r"ultra rose", "Martini Olive": r"martini olive",
    "Pacific Blue": r"pacific blue", "Emergency Yellow": r"emergency yellow", "Response Pink": r"response pink",
    "Moss": r"\bmoss\b", "Racing Green": r"racing green", "Ultra Berry": r"ultra berry",
    "Indocyanine Green": r"indocyanine", "Desert Rose": r"desert rose", "Magic Purple": r"magic purple",
    "Forest Green": r"forr?est green", "Rosewood": r"rosewood", "Spruce": r"\bspruce\b", "Sunlight": r"\bsunlight\b",
    "Terracotta": r"terra ?cotta", "Lavender": r"lavender", "Teal": r"\bteal\b", "Iris": r"\biris\b",
    "Slate": r"\bslate\b", "Purple Jolt": r"purple jolt", "Night Sky": r"night sky", "Amethyst": r"amethyst",
    "Limeade": r"limeade", "Evergreen": r"evergreen", "Chambray": r"chambray", "Dark Cherry": r"dark cherry", "Cherry": r"(?<!dark )\bcherry\b", "Bonsai": r"\bbonsai\b", "Seaglass": r"sea ?glass",
}
STYLES = {  # name: (regex, type)
    "Isabel (wide-leg pant)": (r"\bisab+el+[ae]?s?\b|\bisabella", "pant"),
    "Zamora (jogger)": (r"\bzamoras?\b", "pant"), "Uman (relaxed pant)": (r"\bumans?\b", "pant"),
    "Kade (cargo pant)": (r"\bkades?\b", "pant"), "Shelby (wide-leg pant)": (r"\bshelby", "pant"),
    "Dowa (pant)": (r"\bdowas?\b", "pant"), "Livingston (pant)": (r"\blivingstons?\b", "pant"),
    "Yola (pant)": (r"\byolas?\b", "pant"), "Davia (pant)": (r"\bdavias?\b", "pant"),
    "Allison (pant)": (r"\ballisons?\b", "pant"), "Rochelle": (r"\brochelles?\b", "other"),
    "Seville (scrublegging)": (r"\bseville", "pant"), "Tansen (men's jogger)": (r"\btansens?\b", "pant"),
    "Cairo (men's pant)": (r"\bcairos?\b", "pant"), "Axim (men's cargo)": (r"\baxims?\b", "pant"),
    "Pisco (men's)": (r"\bpiscos?\b", "pant"),
    "Catarina (top)": (r"\bcat[ae]rinas?\b", "top"), "Rafaela (top)": (r"\brafaelas?\b", "top"),
    "Casma (top)": (r"\bcasmas?\b", "top"), "Montex (top)": (r"\bmontex", "top"),
    "Marseille (top)": (r"\bmarseilles?\b", "top"), "Addison (top)": (r"\baddisons?\b", "top"),
    "Leon (men's top)": (r"\bleons?\b", "top"),
    "Sydney (jacket)": (r"\bsydney\b(?=.{0,40}jacket)|sydney jacket", "jacket"),
    "Cobaki (jacket)": (r"\bcobaki", "jacket"),
}
CATEGORIES = {
    "Wide-leg / flare (any)": r"\bwide[- ]?leg|\bflare[ds]?\b|\bbootcut",
    "Joggers (any)": r"\bjoggers?\b", "Cargo (any)": r"\bcargo", "High-waisted / high-rise": r"high[- ]?(?:waist|rise)",
    "Jackets / fleece / sherpa": r"\bjackets?\b|\bfleece|\bsherpa|\bbomber", "Underscrubs": r"underscrub",
    "FORMx": r"\bformx\b", "FIONx": r"\bfionx\b", "ContourKnit": r"contour ?knit", "Kids": r"\bkids?\b",
    "Shoes / clogs": r"\bshoes?\b|\bclogs?\b|\bsneakers?\b", "Bags / totes": r"\btotes?\b|\bbags?\b",
    "Petite / tall sizing": r"\bpetite\b|\btall\b",
}
DEMAND_RE = re.compile(r"\brestock|sold out|out of stock|bring (?:it |them )?back|\bwish\b|\bISO\b|looking for|"
                       r"\bwant(?:ed)?\b|\bneed\b|\bhope\b|please|\bcore colou?r|\bobsessed\b|\blove\b|favou?rite", re.I)
DISCONT_RE = re.compile(r"discontinu|bring (?:it |them |back)|stopped (?:making|dropping)|no (?:longer|more) (?:make|making|selling)|come back", re.I)
COMPLAINT_RE = re.compile(r"\bfad(?:e|ed|ing)\b|\bpill(?:ing|ed|s)?\b|see[- ]?through|\bugly\b|disappoint|"
                          r"\bhate\b|\breturn(?:ed|ing)?\b|too (?:small|big|tight|short|long)|\bshr[ui]nk|\bripped\b", re.I)
FACTORY_RE = re.compile(r"made in (jordan|vietnam|indonesia|cambodia|china|bangladesh|egypt|guatemala|honduras|"
                        r"el salvador|mexico|india|sri lanka)", re.I)


def win(m):
    for k, (a, b) in WINDOWS.items():
        if a <= m <= b:
            return k
    return None


def rank(df, items, sia):
    tot = df.groupby("window").size()
    rows = []
    for name, rx in items.items():
        rx = re.compile(rx if isinstance(rx, str) else rx[0], re.I)
        hit = df[df["body"].str.contains(rx)]
        r = {"item": name}
        for w in WINDOWS:
            n = int((hit["window"] == w).sum())
            r[f"{w}_mentions"] = n
            r[f"{w}_share_pct"] = round(100 * n / tot.get(w, 1), 2)
        rec = hit[hit["window"] == "recent"]
        r["recent_threads"] = rec["link_id"].where(rec["link_id"] != "", rec["id"]).nunique()
        r["recent_upvotes"] = int(rec["score"].clip(lower=0).sum())
        r["recent_demand_mentions"] = int(rec["body"].str.contains(DEMAND_RE).sum())
        r["recent_complaint_mentions"] = int(rec["body"].str.contains(COMPLAINT_RE).sum())
        r["recent_discontinued_or_bring_back"] = int(rec["body"].str.contains(DISCONT_RE).sum())
        r["recent_sentiment"] = round(rec["body"].map(lambda t: sia.polarity_scores(t[:2000])["compound"]).mean(), 3) \
            if len(rec) else None
        r["change_vs_prior_pct"] = round(100 * (r["recent_share_pct"] / r["prior_share_pct"] - 1), 0) \
            if r["prior_share_pct"] else None
        r["change_vs_year_ago_pct"] = round(100 * (r["recent_share_pct"] / r["year_ago_share_pct"] - 1), 0) \
            if r["year_ago_share_pct"] else None
        if not isinstance(items[name], str):
            r["type"] = items[name][1]
        rows.append(r)
    return pd.DataFrame(rows).sort_values("recent_mentions", ascending=False)


def monthly(df, items, months):
    out = {}
    for name, rx in items.items():
        rx = re.compile(rx if isinstance(rx, str) else rx[0], re.I)
        out[name] = df[df["body"].str.contains(rx)].groupby("month").size().reindex(months, fill_value=0)
    m = pd.DataFrame(out)
    m.insert(0, "all_figs_rows", df.groupby("month").size().reindex(months, fill_value=0))
    return m


def chart(rk, title, path, top=20):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    C = A.COLORS
    d = rk.head(top).iloc[::-1]
    y = range(len(d))
    fig, ax = plt.subplots(figsize=(9, 0.36 * len(d) + 1.6), dpi=150)
    for i, (p, r) in enumerate(zip(d["prior_share_pct"], d["recent_share_pct"])):
        ax.plot([p, r], [i, i], color=C["grid"], lw=2.5, zorder=1, solid_capstyle="round")
    ax.scatter(d["prior_share_pct"], y, s=42, color=C["s1"], zorder=2, label="Dec 2025 - May 2026",
               edgecolor="white", linewidth=1.2)
    ax.scatter(d["recent_share_pct"], y, s=42, color=C["s2"], zorder=3, label="Jun - Nov 2026",
               edgecolor="white", linewidth=1.2)
    xmax = max(d["prior_share_pct"].max(), d["recent_share_pct"].max())
    for i, (_, r) in enumerate(d.iterrows()):
        ch = r["change_vs_prior_pct"]
        lab = f"{int(r['recent_mentions']):,}" + (f"  ({ch:+.0f}%)" if pd.notna(ch) else "")
        ax.text(xmax * 1.04, i, lab, va="center", fontsize=7.5, color=C["muted"])
    ax.set_yticks(list(y))
    ax.set_yticklabels(d["item"], fontsize=8.5, color=C["text"])
    ax.set_xlim(0, xmax * 1.32)
    ax.set_xlabel("% of FIGS posts + comments mentioning it", fontsize=8.5, color=C["muted"])
    ax.grid(axis="x", color=C["grid"], lw=0.8, zorder=0)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(colors=C["muted"], length=0, labelsize=8)
    ax.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0, -0.07 * 20 / (len(d) + 4)), ncol=2)
    ax.set_title(title, loc="left", fontsize=11, color=C["text"])
    ax.text(1.0, 1.01, "recent mentions (change in share vs prior 6 mo)", transform=ax.transAxes, ha="right",
            fontsize=7, color=C["muted"])
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    sia = SentimentIntensityAnalyzer()
    os.makedirs(OUT, exist_ok=True)
    df = H.load_all()
    df = df[df["month"] >= WINDOWS["year_ago"][0]].copy()
    df["window"] = df["month"].map(win)
    styles_all = {**STYLES, **{k: (v, "category") for k, v in CATEGORIES.items()}}

    rc = rank(df, COLORS, sia)
    rs = rank(df, styles_all, sia)
    rc.to_csv(os.path.join(OUT, "colors_ranked.csv"), index=False)
    rs.to_csv(os.path.join(OUT, "styles_ranked.csv"), index=False)

    months = A.all_months(df)[-18:]
    d18 = df[df["month"].isin(months)]
    monthly(d18, {k: COLORS[k] for k in dict.fromkeys(list(rc["item"].head(20)) + list(rc.sort_values("year_ago_mentions", ascending=False)["item"].head(10)))}, months).to_csv(os.path.join(OUT, "colors_monthly.csv"))
    monthly(d18, {k: styles_all[k] for k in rs["item"].head(25)}, months).to_csv(os.path.join(OUT, "styles_monthly.csv"))

    rec = df[df["window"] == "recent"]
    q = []
    for kind, rk, items in [("color", rc, COLORS), ("style", rs[rs["type"] != "category"], styles_all)]:
        for name in rk["item"].head(10):
            rx = items[name] if isinstance(items[name], str) else items[name][0]
            rx = re.compile(rx, re.I)
            for _, r in rec[rec["body"].str.contains(rx)].sort_values("score", ascending=False).head(3).iterrows():
                q.append({"kind": kind, "item": name, "date": r["date"], "subreddit": r["subreddit"],
                          "score": r["score"], "snippet": A.snippet(r["body"], rx, 300),
                          "permalink": r["permalink"] if r["permalink"].startswith("http")
                          else "https://www.reddit.com" + r["permalink"]})
    pd.DataFrame(q).to_csv(os.path.join(OUT, "colors_styles_quotes.csv"), index=False)

    fm = df.assign(factory=df["body"].str.extract(FACTORY_RE, expand=False).str.title()).dropna(subset=["factory"])
    fm.groupby(["factory", "window"]).size().unstack(fill_value=0).to_csv(os.path.join(OUT, "factory_mentions.csv"))

    chart(rc, "Most-discussed FIGS colors, Jun - Nov 2026", os.path.join(OUT, "chart_colors.png"))
    chart(rs[rs["type"] != "category"], "Most-discussed FIGS styles, Jun - Nov 2026", os.path.join(OUT, "chart_styles.png"), top=16)
    pd.set_option("display.width", 250)
    cols = ["item", "recent_mentions", "recent_share_pct", "prior_share_pct", "year_ago_share_pct",
            "change_vs_prior_pct", "change_vs_year_ago_pct", "recent_threads", "recent_upvotes",
            "recent_demand_mentions", "recent_complaint_mentions", "recent_discontinued_or_bring_back", "recent_sentiment"]
    print(df.groupby("window").size().to_dict())
    print(rc[cols].head(30).to_string(index=False))
    print(rs[cols + ["type"]].to_string(index=False))
    print(fm.groupby(["factory", "window"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()

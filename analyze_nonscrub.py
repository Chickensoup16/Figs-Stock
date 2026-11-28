#!/usr/bin/env python3
"""
Which FIGS non-scrubwear items get talked about, and did non-scrub talk move in 4Q25?

    python3 analyze_nonscrub.py

What "non-scrubwear" means here
    FIGS reports net revenue in two lines: scrubwear and non-scrubwear. Its filings describe the non-scrub line as
    lab coats, underscrubs, outerwear (fleeces and scrub jackets), compression socks, footwear, lifestyle/loungewear
    and other accessories. Scrub tops (including long-sleeve scrub tops such as Nala or Catarina Long Sleeve), scrub
    pants, scrub leggings (Seville), jumpsuits and bodysuits are scrubwear and are NOT counted. Kids' scrubs and
    licensed-character scrubs (Star Wars, Spider-Man) are scrubs, so they are left out too.
    Item list below follows FIGS's own product names (Sydney, Cobaki, On-Shift Fleece / Sweater Knit / High Pile
    Fleece Bomber, Salta underscrub, FIGS x New Balance) as they appear in the r/Figsscrubs text.

Generic nouns (jacket, socks, shoes, bag) often mean another brand ("lululemon define jacket", "Bombas compression
socks", "Hokas"). A mention is dropped when another apparel/footwear brand is named within 40 characters of it.

Outputs (output/)
    nonscrub_quarterly.csv      absolute mentions per item and category per quarter, 1Q24 - 4Q26 (4Q26 to Nov 27)
    nonscrub_ranked.csv         per item: mentions in Jun-Nov 2026, Dec25-May26, Jun-Nov 2025, share and change
    nonscrub_quotes.csv         top-scored recent rows for the leading items
    chart_nonscrub_items.png    most-mentioned non-scrub items, last 12 months, vs the 12 months before
    chart_nonscrub_quarterly.png  quarterly mentions by category, 4Q25 highlighted
"""
import os
import re

import pandas as pd

import analyze_figs as A
import analyze_history as H
from analyze_mentions_quarterly import qlabel, quarter

OUT = "output"
START = "2024-01"
FOCUS = "2025Q4"
OTHER_BRANDS = re.compile(
    r"lululemon|\blulu\b|bombas|hoka|\bnike|on ?clouds?|dansko|crocs|brooks|asics|patagonia|patagucci|north face|"
    r"medelita|jaanuu|barco|cherokee|carhartt|amazon|skims|vuori|uniqlo|costco|target|old navy|aerie|\balo\b|"
    r"mandala|wonderwink|healing hands|grey'?s anatomy|koi\b|landau|dickies|uggs?|birkenstock|clove|adidas|"
    r"under armou?r|columbia|marmot|arc'?teryx|shein|temu|dhgate|etsy|walmart", re.I)

# item: (category, regex). Regexes are matched case-insensitively.
ITEMS = {
    # Outerwear
    "Sydney scrub jacket / vest": ("Outerwear", r"\bsydney\b(?=.{0,40}\b(?:jacket|vest|cya)\b)|\bcya sydney|"
                                                r"\b(?:jacket|vest)s?\b.{0,30}\bsydney\b|\bsydneys\b"),
    "Cobaki scrub jacket": ("Outerwear", r"\bcobaki"),
    "On-Shift High Pile Fleece Bomber": ("Outerwear", r"high[- ]?pile"),
    "On-Shift Fleece jacket": ("Outerwear", r"(?:on[- ]?)?shift fleece(?! bomber)"),
    "On-Shift Sweater Knit jacket / vest": ("Outerwear", r"sweater ?knit"),
    "On-Shift ContourKnit jacket": ("Outerwear", r"(?:on[- ]?shift )?contour ?knit (?:scrub )?(?:jacket|cropped)|"
                                                 r"on[- ]?shift contour"),
    "Sherpa jacket": ("Outerwear", r"\bsherpa"),
    "Puffer / packable": ("Outerwear", r"\bpuffer|\bpackable"),
    "Other bombers (Float, Labelle)": ("Outerwear", r"float bomber|\blabelle|(?<!fleece )(?<!pile )\bbombers?\b"),
    "Embroidered jacket / vest (name, credentials)": ("Outerwear", r"embroider\w*.{0,40}\b(?:jacket|vest|fleece)|"
                                                                    r"\b(?:jacket|vest|fleece).{0,40}embroider"),
    "Jacket / fleece / vest (any)": ("Outerwear", r"\bjackets?\b|\bfleeces?\b|\bvests?\b|\bsherpa|\bbombers?\b|"
                                                  r"\bpuffer|\bshacket"),
    # Underscrubs
    "Salta underscrub": ("Underscrubs", r"\bsalta"),
    "Underscrub (any)": ("Underscrubs", r"under ?scrubs?|underacrub|base ?layer"),
    # Lab coats
    "Lab coat / white coat": ("Lab coats", r"lab ?coats?|white ?coats?"),
    # Compression socks
    "Compression socks": ("Socks", r"compression socks?|\bsocks?\b"),
    # Footwear
    "FIGS x New Balance / FIGS sneakers": ("Footwear", r"new balance|figs (?:shoes?|sneakers?)|sneakers? (?:from|by) figs|"
                                                       r"sneaker drop|the sneakers"),
    # Lifestyle / loungewear
    "Loungewear / sweatshirts / graphic tees": ("Lifestyle", r"lounge ?wear|sweatshirts?|hoodies?|graphic tees?|"
                                                             r"quarter[- ]?zips?|crewneck sweat"),
    # Accessories
    "Tote bags": ("Accessories", r"\btotes?\b"),
    "Backpacks / work bags": ("Accessories", r"\bbackpacks?\b|shift bag|lunch bag|crossbody|belt bag|fanny pack"),
    "Scrub caps": ("Accessories", r"scrub caps?|surgical caps?|scrub hats?"),
    "Water bottles / badge reels": ("Accessories", r"water bottles?|badge reels?|tumblers?"),
}
CATEGORY_ANY = {"Outerwear": "Jacket / fleece / vest (any)", "Underscrubs": "Underscrub (any)"}
WINDOWS = {"last_12m": ("2025-12", "2026-11"), "prior_12m": ("2024-12", "2025-11")}


def figs_hits(body, rx):
    """True if at least one match is not next to another brand's name."""
    for m in rx.finditer(body):
        ctx = body[max(0, m.start() - 40):m.end() + 40]
        if not OTHER_BRANDS.search(ctx):
            return True
    return False


def hit_matrix(df):
    cols = {}
    for name, (_, rx) in ITEMS.items():
        r = re.compile(rx, re.I | re.S)
        pre = df["body"].str.contains(r)
        cols[name] = pre & df["body"].where(pre, "").map(lambda t, r=r: figs_hits(t, r) if t else False)
    hm = pd.DataFrame(cols)
    for cat in {c for c, _ in ITEMS.values()}:
        members = [n for n, (c, _) in ITEMS.items() if c == cat]
        hm[f"[{cat}]"] = hm[members].any(axis=1)
    hm["[Any non-scrub]"] = hm[[c for c in hm.columns if c.startswith("[") and c != "[Any non-scrub]"]].any(axis=1)
    return hm


def chart_items(rk, path, top=16):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    C = A.COLORS
    d = rk[~rk["item"].str.contains(r"\(any\)") & ~rk["item"].str.startswith("[")].head(top).iloc[::-1]
    y = list(range(len(d)))
    fig, ax = plt.subplots(figsize=(9.5, 0.36 * len(d) + 1.9), dpi=150)
    h = 0.38
    ax.barh([i + h / 2 for i in y], d["prior_12m"], h - 0.04, color=C["s1"], label="Dec 2024 - Nov 2025", zorder=2)
    ax.barh([i - h / 2 for i in y], d["last_12m"], h - 0.04, color=C["s2"], label="Dec 2025 - Nov 2026", zorder=2)
    for i, (_, r) in enumerate(d.iterrows()):
        ax.text(r["last_12m"] + 1.5, i - h / 2, f"{int(r['last_12m'])}", va="center", fontsize=7.5, color=C["text"])
        ax.text(r["prior_12m"] + 1.5, i + h / 2, f"{int(r['prior_12m'])}", va="center", fontsize=7.5, color=C["muted"])
    ax.set_yticks(y)
    ax.set_yticklabels([f"{n}  ·  {c}" for n, c in zip(d["item"], d["category"])], fontsize=8.5, color=C["text"])
    ax.set_xlim(0, max(d["last_12m"].max(), d["prior_12m"].max()) * 1.15)
    ax.set_xlabel("Posts + comments mentioning the item", fontsize=8.5, color=C["muted"])
    ax.grid(axis="x", color=C["grid"], lw=0.8, zorder=0)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(colors=C["muted"], length=0, labelsize=8)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.set_title("Most-mentioned FIGS non-scrubwear items: last 12 months vs the 12 before", loc="left", fontsize=11,
                 color=C["text"])
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_quarterly(qc, quarters, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    C = A.COLORS
    panels = ["[Any non-scrub]", "[Outerwear]", "[Underscrubs]", "[Accessories]", "[Lifestyle]", "[Socks]",
              "[Footwear]", "[Lab coats]"]
    fig, axes = plt.subplots(2, 4, figsize=(13, 5.8), dpi=150)
    x = list(range(len(quarters)))
    fi = quarters.index(FOCUS)
    for ax, p in zip(axes.flat, panels):
        v = qc[p].values
        bars = ax.bar(x, v, color=[C["s2"] if i == fi else C["s1"] for i in x], width=0.72, zorder=2)
        bars[-1].set_alpha(0.45)
        ax.text(fi, v[fi], f"{v[fi]:,}", ha="center", va="bottom", fontsize=7, color=C["text"])
        ax.text(x[-1], v[-1], f"{v[-1]:,}", ha="center", va="bottom", fontsize=7, color=C["muted"])
        ax.set_title(p.strip("[]") if p != "[Any non-scrub]" else "All non-scrubwear", loc="left", fontsize=9.5,
                     color=C["text"])
        ax.set_ylim(0, max(v.max(), 1) * 1.22)
        ax.set_xticks([i for i in x if quarters[i].endswith("Q4")])
        ax.set_xticklabels([qlabel(quarters[i]) for i in x if quarters[i].endswith("Q4")], fontsize=7,
                           color=C["muted"])
        A._style(ax)
        ax.tick_params(axis="y", labelsize=7)
    fig.suptitle("FIGS non-scrubwear mentions per quarter by category, 1Q24 - 4Q26", x=0.01, y=0.995, ha="left",
                 fontsize=12, color=C["text"])
    fig.text(0.01, 0.952, "Posts + comments naming an item in the category. Orange = 4Q25. Faded last bar = 4Q26 to "
             "Nov 27. Each panel has its own scale.", fontsize=8.5, color=C["muted"])
    fig.tight_layout(rect=(0, 0, 1, 0.945))
    fig.savefig(path)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    df = H.load_all()
    df = df[df["month"] >= START].reset_index(drop=True)
    df["q"] = df["month"].map(quarter)
    quarters = sorted(df["q"].unique())
    hm = hit_matrix(df)

    qc = hm.groupby(df["q"]).sum().reindex(quarters, fill_value=0)
    qc.insert(0, "ALL FIGS rows", df.groupby("q").size().reindex(quarters))
    qc["Non-scrub % of all FIGS rows"] = (100 * qc["[Any non-scrub]"] / qc["ALL FIGS rows"]).round(1)
    out = qc.copy()
    out.index = [qlabel(q) for q in quarters]
    out.index.name = "quarter"
    out.T.to_csv(os.path.join(OUT, "nonscrub_quarterly.csv"))

    rows = []
    for name in list(ITEMS) + [c for c in hm.columns if c.startswith("[")]:
        r = {"item": name, "category": ITEMS[name][0] if name in ITEMS else "category total"}
        for w, (a, b) in WINDOWS.items():
            msk = (df["month"] >= a) & (df["month"] <= b)
            r[w] = int(hm.loc[msk, name].sum())
            r[f"{w}_share_pct"] = round(100 * r[w] / msk.sum(), 2)
        r["change_pct"] = round(100 * (r["last_12m"] / r["prior_12m"] - 1)) if r["prior_12m"] else None
        r["share_change_pct"] = round(100 * (r["last_12m_share_pct"] / r["prior_12m_share_pct"] - 1)) \
            if r["prior_12m_share_pct"] else None
        for q in ["2024Q4", "2025Q3", "2025Q4"]:
            r[qlabel(q)] = int(qc.at[q, name])
        rows.append(r)
    rk = pd.DataFrame(rows).sort_values("last_12m", ascending=False)
    rk.to_csv(os.path.join(OUT, "nonscrub_ranked.csv"), index=False)

    quotes = []
    rec = df["month"] >= "2025-10"
    for name in [n for n in rk["item"] if n in ITEMS][:12]:
        h = df[rec & hm[name]].sort_values("score", ascending=False).head(4)
        rx = re.compile(ITEMS[name][1], re.I | re.S)
        for _, r in h.iterrows():
            quotes.append({"item": name, "date": r["date"], "score": r["score"],
                           "snippet": A.snippet(r["body"], rx, 300),
                           "permalink": r["permalink"] if r["permalink"].startswith("http")
                           else "https://www.reddit.com" + r["permalink"]})
    pd.DataFrame(quotes).to_csv(os.path.join(OUT, "nonscrub_quotes.csv"), index=False)

    chart_items(rk, os.path.join(OUT, "chart_nonscrub_items.png"))
    chart_quarterly(qc, quarters, os.path.join(OUT, "chart_nonscrub_quarterly.png"))
    pd.set_option("display.width", 220)
    print(out[[c for c in out.columns if c.startswith("[") or c.startswith("ALL") or c.startswith("Non")]].to_string())
    print(rk.to_string(index=False))


if __name__ == "__main__":
    main()

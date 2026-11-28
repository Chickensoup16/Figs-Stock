#!/usr/bin/env python3
"""
Absolute mentions of the top FIGS colors and styles by quarter, 1Q24 - 4Q26, to see what moved in 4Q25.

    python3 analyze_mentions_quarterly.py

Outputs (output/)
    mentions_quarterly.csv          absolute mentions per item per quarter (+ all FIGS rows per quarter)
    mentions_4q25_drivers.csv       per item: 4Q24, 3Q25, 4Q25 mentions and the absolute changes
    chart_mentions_quarterly.png    small multiples: top colors and styles, quarterly bars, 4Q25 highlighted
    chart_4q25_drivers.png          which colors/styles added the most mentions in 4Q25 vs 4Q24
4Q26 is quarter-to-date (Oct 1 - Nov 27, 2026).
"""
import os
import re

import pandas as pd

import analyze_figs as A
import analyze_history as H
from analyze_colors_styles import COLORS, STYLES

OUT = "output"
START = "2024-01"
FOCUS = "2025Q4"
N_TOP = 8


def quarter(m):
    p = pd.Period(m, freq="M").asfreq("Q")
    return f"{p.year}Q{p.quarter}"


def qlabel(q):
    return f"{q[-1]}Q{q[2:4]}"


def counts(df, items, quarters):
    out = {}
    for name, rx in items.items():
        rx = re.compile(rx if isinstance(rx, str) else rx[0], re.I)
        out[name] = df[df["body"].str.contains(rx)].groupby("q").size().reindex(quarters, fill_value=0)
    return pd.DataFrame(out)


def small_multiples(qc, colors, styles, quarters, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    C = A.COLORS
    items = [("Colors", c) for c in colors] + [("Styles", s) for s in styles]
    ncol = 4
    nrow = (len(items) + ncol - 1) // ncol
    fig, axes = plt.subplots(nrow, ncol, figsize=(13, 2.3 * nrow + 1.2), dpi=150)
    x = list(range(len(quarters)))
    fi = quarters.index(FOCUS)
    for ax, (grp, name) in zip(axes.flat, items):
        v = qc[name].values
        cols = [C["s2"] if i == fi else C["s1"] for i in x]
        bars = ax.bar(x, v, color=cols, width=0.72, zorder=2)
        bars[-1].set_alpha(0.45)                                  # 4Q26 is quarter-to-date
        ax.text(fi, v[fi], f"{v[fi]:,}", ha="center", va="bottom", fontsize=7, color=C["text"])
        ax.text(x[-1], v[-1], f"{v[-1]:,}", ha="center", va="bottom", fontsize=7, color=C["muted"])
        ax.set_title(f"{name}", loc="left", fontsize=9, color=C["text"])
        ax.set_ylim(0, max(v.max(), 1) * 1.22)
        ax.set_xticks([i for i in x if quarters[i].endswith("Q4")])
        ax.set_xticklabels([qlabel(quarters[i]) for i in x if quarters[i].endswith("Q4")], fontsize=7,
                           color=C["muted"])
        A._style(ax)
        ax.tick_params(axis="y", labelsize=7)
    for ax in list(axes.flat)[len(items):]:
        ax.axis("off")
    fig.suptitle("Mentions per quarter of the top FIGS colors (rows 1-2) and styles (rows 3-4), 1Q24 - 4Q26",
                 x=0.01, y=0.995, ha="left", fontsize=12, color=C["text"])
    fig.text(0.01, 0.958, "Absolute count of posts + comments naming the item (r/Figsscrubs + clinician subs). "
             "Orange = 4Q25. Faded last bar = 4Q26 to Nov 27. Each panel has its own scale.",
             fontsize=8.5, color=C["muted"])
    fig.tight_layout(rect=(0, 0, 1, 0.935))
    fig.savefig(path)
    plt.close(fig)


def drivers_chart(dr, path, top=16):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    C = A.COLORS
    d = dr.head(top).iloc[::-1]
    y = range(len(d))
    fig, ax = plt.subplots(figsize=(9.5, 0.34 * len(d) + 1.8), dpi=150)
    ax.barh(y, d["chg_4q25_vs_4q24"], color=[C["s1"] if t == "color" else C["s2"] for t in d["kind"]],
            height=0.66, zorder=2)
    for i, (_, r) in enumerate(d.iterrows()):
        ax.text(r["chg_4q25_vs_4q24"] + 2, i, f"+{int(r['chg_4q25_vs_4q24'])}   ({int(r['4Q24'])} → {int(r['4Q25'])})",
                va="center", fontsize=7.5, color=C["muted"])
    ax.set_yticks(list(y))
    ax.set_yticklabels(d["item"], fontsize=8.5, color=C["text"])
    ax.set_xlim(0, d["chg_4q25_vs_4q24"].max() * 1.45)
    ax.set_xlabel("Added mentions, 4Q25 vs 4Q24", fontsize=8.5, color=C["muted"])
    ax.grid(axis="x", color=C["grid"], lw=0.8, zorder=0)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(colors=C["muted"], length=0, labelsize=8)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=C["s1"], label="color"), Patch(color=C["s2"], label="style")], frameon=False,
              fontsize=8, loc="lower right")
    ax.set_title("What added the most mentions in 4Q25 vs a year earlier", loc="left", fontsize=11, color=C["text"])
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    df = H.load_all()
    df = df[df["month"] >= START].copy()
    df["q"] = df["month"].map(quarter)
    quarters = sorted(df["q"].unique())
    qc = pd.concat([counts(df, COLORS, quarters), counts(df, STYLES, quarters)], axis=1)
    qc.insert(0, "ALL FIGS rows", df.groupby("q").size().reindex(quarters))
    qc.index = [qlabel(q) for q in quarters]
    qc.index.name = "quarter"
    qc.T.to_csv(os.path.join(OUT, "mentions_quarterly.csv"))
    qc.index = quarters

    window = [q for q in quarters if q >= "2025Q3"]
    tc = qc[list(COLORS)].loc[window].sum().sort_values(ascending=False).head(N_TOP).index.tolist()
    ts = qc[list(STYLES)].loc[window].sum().sort_values(ascending=False).head(N_TOP).index.tolist()
    small_multiples(qc, tc, ts, quarters, os.path.join(OUT, "chart_mentions_quarterly.png"))

    rows = []
    for kind, items in [("color", COLORS), ("style", STYLES)]:
        for k in items:
            rows.append({"item": k, "kind": kind, "4Q24": qc.at["2024Q4", k], "3Q25": qc.at["2025Q3", k],
                         "4Q25": qc.at["2025Q4", k], "1Q26": qc.at["2026Q1", k]})
    dr = pd.DataFrame(rows)
    dr["chg_4q25_vs_4q24"] = dr["4Q25"] - dr["4Q24"]
    dr["chg_4q25_vs_3q25"] = dr["4Q25"] - dr["3Q25"]
    tot = qc["ALL FIGS rows"]
    dr["share_of_all_added_rows_pct"] = (100 * dr["chg_4q25_vs_4q24"] / (tot["2025Q4"] - tot["2024Q4"])).round(1)
    dr = dr.sort_values("chg_4q25_vs_4q24", ascending=False)
    dr.to_csv(os.path.join(OUT, "mentions_4q25_drivers.csv"), index=False)
    drivers_chart(dr, os.path.join(OUT, "chart_4q25_drivers.png"))
    print("all rows by quarter:", tot.to_dict())
    print(dr.head(20).to_string(index=False))


if __name__ == "__main__":
    main()

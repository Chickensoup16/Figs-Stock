# FIGS colors and styles: what people are talking about (Jun–Nov 2026)

*Source: r/Figsscrubs posts and comments plus FIGS posts in clinician subreddits, as archived by Arctic Shift through Nov 27, 2026. More than 99% of rows are from r/Figsscrubs, so this is the enthusiast view. Made by `analyze_colors_styles.py`.*

**Method.** "Share" is the % of FIGS posts and comments that mention the item. It is compared across three windows:
- recent: Jun–Nov 2026 (10,225 rows);
- prior: Dec 2025–May 2026 (7,793 rows);
- a year ago: Jun–Nov 2025 (5,218 rows).

Using share rather than raw counts removes the subreddit's own growth. Name lists were mined from the text and checked in context. This measures talk, not units sold. A color can be discussed because it's loved, because it sold out, or because it's see-through.

## Bottom line

- **Espresso is the color fans want, and it behaves like a scarcity product.**
  - It is the #1 color by a wide margin: 376 recent mentions, 3.7% of all rows, twice Black.
  - Its share is up 37% on the prior six months and 78% on a year ago.
  - Talk spikes with each limited drop: Oct 2025, Apr 2026, Jul 2026 and Oct 2026 (182 mentions, the record). It falls back between drops.
  - The top post asks why FIGS can't "give their customers what they want… Espresso is THE most sought after color way" (69 upvotes).
- **Core neutrals are steady.** Black and Navy hold about 1.6–1.8% share each, roughly flat. Fans repeatedly ask for **Dark Harbor** (+31%) and **Hunter Green** (+113%) to be core colors, and Smokey Taupe is up 96%.
- **The newest drops are generating talk, much of it negative.**
  - **Fight Club Pink and F\*ing Pink** from the 2026 breast cancer collection: +289% and +94%. Fight Club Pink has the lowest sentiment of any major color (≈0.02). The posts are try-ons asking whether it's see-through, plus anger at resellers.
  - **Seaglass** (+333%) draws as many complaints as demand mentions (14 vs 10), mostly about being see-through.
  - **Deep Purple and Amethyst** are new, with small numbers.
- **Last year's heat colors have cooled:** Caribbean Blue −89% vs a year ago (it was a top-3 color in 2025), Royal Blue −51% vs the prior six months, and Butter Yellow −42%.
- **Isabel wide-leg is the dominant style, and it keeps growing.**
  - #1 style: 449 mentions, 4.4% share.
  - Up 20% on the prior six months and 68% on a year ago.
  - Shelby, the ultra-wide-leg, is up 174% YoY from a small base.
- **The shift from joggers to wide-leg is clear:**
  - Zamora joggers −52% YoY;
  - "joggers" overall −31%;
  - Kade cargo −33%;
  - cargo overall −66%.
- **Tops are rising:** Catarina +31% and Rafaela +50% vs the prior six months.
- **New categories are adding talk:**
  - Underscrubs +128%.
  - Kids, launched Oct 2026, went from ~0 to 51 mentions in a month. Reaction was mixed ("Who asked for this?").
  - Bags and totes are up 61%, driven by a tote promotion.
- **Fans of older fits are vocal, and their styles are being cut.**
  - Uman has the most "discontinued / bring it back" mentions of any item (23 of 146). Dowa (16 of 85), high-waisted Zamora, Yola and Livingston follow.
  - Typical lines: "They stopped dropping high waisted umans months ago", "Why would they discontinue regular rise pants like the Livingston? Lost a whole group of customers."
  - Read: FIGS is narrowing the range around Isabel, Catarina and Rafaela, and loyal customers of other fits are noticing.
- **Watch item: fit and fabric complaints are tied to the new product.**
  - The top Oct–Nov 2026 posts link new colors (Smokey Taupe, Moss, Martini Olive) and new Isabel and Zamora pairs to thinner fabric, pilling and tighter sizing. Examples: "My Isabella pants are already pilling after 2 wash", "The new small is even smaller…".
  - Isabel's complaint count (89) is the highest of any style, though it's still only 20% of its mentions.
  - Some fans attribute fit differences to the factory ("Vietnam fit are superior to Jordan"). This comes up only about 10 times per window.

## Top 10 colors, Jun–Nov 2026

| Color | Mentions | Share | vs prior 6 mo | vs year ago |
|---|---|---|---|---|
| Espresso | 376 | 3.7% | +37% | +78% |
| Black | 182 | 1.8% | −7% | +8% |
| Navy | 166 | 1.6% | −3% | −15% |
| Fight Club Pink (BCA 2026) | 72 | 0.7% | +289% | new |
| Ceil Blue | 59 | 0.6% | −22% | −2% |
| Hunter Green | 50 | 0.5% | +113% | −40% |
| Royal Blue | 50 | 0.5% | −51% | −17% |
| Dark Harbor | 48 | 0.5% | +31% | −36% |
| Smokey Taupe | 48 | 0.5% | +96% | +213% |
| Moss | 43 | 0.4% | +27% | +17% |

## Top 10 styles, Jun–Nov 2026

| Style | Mentions | Share | vs prior 6 mo | vs year ago | "Bring back" mentions |
|---|---|---|---|---|---|
| Isabel (wide-leg pant) | 449 | 4.4% | +20% | +68% | 9 |
| Catarina (top) | 218 | 2.1% | +31% | +10% | 1 |
| Rafaela (top) | 203 | 2.0% | +50% | +38% | 8 |
| Zamora (jogger) | 154 | 1.5% | −30% | −52% | 6 |
| Uman (relaxed pant) | 146 | 1.4% | −2% | −18% | 23 |
| Kade (cargo pant) | 136 | 1.3% | −28% | −33% | 2 |
| Livingston (pant) | 98 | 1.0% | −22% | −34% | 7 |
| Dowa (pant) | 85 | 0.8% | +14% | −19% | 16 |
| Yola (pant) | 80 | 0.8% | −32% | −54% | 7 |
| Shelby (wide-leg pant) | 64 | 0.6% | +37% | +174% | 1 |

## Caveats

- **Mentions are not sales.** Sold-out items and problem items get talked about more. The demand, complaint and "bring back" columns in the CSVs help tell these apart. They are keyword counts.
- **Small items move a lot on small numbers.** Treat changes on fewer than ~30 mentions as directional.
- **Generic words.** "Black" and "Navy" also catch non-FIGS uses ("black tank top"), so they are overstated a little. Black Friday is excluded.
- **Nov 2026 is partial** (through Nov 27).

## Files (`output/`)

- `chart_colors.png`, `chart_styles.png`: share now vs prior six months, top 20 colors and top 16 styles.
- `colors_ranked.csv`, `styles_ranked.csv`: every item with mentions per window, change, threads, upvotes, demand, complaint and "bring back" counts, and sentiment. The styles file also covers categories: wide-leg, joggers, cargo, jackets, underscrubs, FORMx, kids, shoes, bags, petite/tall.
- `colors_monthly.csv`, `styles_monthly.csv`: monthly mentions for the last 18 months.
- `colors_styles_quotes.csv`: top-upvoted recent posts for the leading items, with links.
- `factory_mentions.csv`: "made in Jordan / Vietnam" mentions.

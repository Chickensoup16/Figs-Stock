# FIGS non-scrubwear: what fans talk about (1Q24–4Q26)

*Source: the same r/Figsscrubs and clinician-subreddit data as the other memos, through Nov 27, 2026. Made by `analyze_nonscrub.py`.*

## What counts as non-scrubwear

FIGS reports revenue in two lines, scrubwear and non-scrubwear. Its filings put the following in non-scrubwear:
- lab coats;
- underscrubs;
- outerwear (fleeces and scrub jackets);
- compression socks;
- lifestyle apparel;
- other non-scrub items, which in practice means footwear (the New Balance collaboration) and accessories (bags, totes, scrub caps).

FY2025 non-scrubwear was $122.2M, 19% of net revenue. In 4Q25 it grew 26.4% to $47.0M, or 23% of the quarter.

**Excluded as scrubwear:**
- Scrub tops, including long-sleeve scrub tops such as Nala or Catarina Long Sleeve.
- Scrub pants, Seville scrub leggings, jumpsuits and bodysuits.
- Kids' scrubs and licensed-character scrubs.

**Brand filter.** Generic words often refer to other brands, e.g. "lululemon Define jacket", "Bombas compression socks" or "Hokas". A mention is dropped when another brand is named within 40 characters of it.

## Bottom line

- **Non-scrub talk is a thin slice, about 3–5% of FIGS rows,** against roughly 20% of revenue. Fans post about scrubs. These counts are small, so read them as direction only.
- **4Q25 was the biggest quarter for outerwear talk until then, and it explains most of the 4Q25 non-scrub rise.**
  - Outerwear mentions went from 44 in 4Q24 to 109 in 4Q25, up 148%. All FIGS rows rose 69% over the same period.
  - Non-scrub share of all rows rose from 3.8% to 4.4%. That fits the reported +26% non-scrubwear revenue growth in 4Q25.
  - The talk was cold-weather and gifting: sherpa (14 mentions in 4Q25, versus 0 a year earlier), the On-Shift High Pile Fleece Bomber, which "just vanished off the website" before Christmas, Cobaki (11) and puffers (5).
  - Name-embroidered jackets also came up (9) as graduation and holiday gifts.
  - A "free On-Shift Sweater Knit Jacket with $150" promotion in Sep 2025 primed this.
- **Underscrubs are the fastest-growing category:** 85 to 241 mentions in the last 12 months versus the 12 before.
  - The 3Q26 spike (106) is mostly the Spider-Man licensed drop plus Salta in new finishes (shimmer, ombré), which sold out.
- **Small categories are growing from small bases.**
  - Scrub caps: 5 → 38, almost all licensed Spider-Man and Star Wars caps, resold at many times the $22 price.
  - Totes: 10 → 30. The Oct 2026 "very large needle" tote was polarizing.
  - Lab coats: 8 → 30, much of it complaints that FIGS dropped the slim white coat.
  - Loungewear and sweatshirts: 10 → 43.
  - Compression socks: 23 → 50.
- **Footwear has been quiet:** about 20 mentions a year, all about the New Balance collaboration and a Sep 2026 sneaker drop.

## Top items (posts + comments, Dec 2025–Nov 2026 vs Dec 2024–Nov 2025)

| Item | Category | Last 12 mo | Prior 12 mo |
|---|---|---|---|
| Compression socks | Socks | 50 | 23 |
| Salta underscrub | Underscrubs | 46 | 31 |
| Loungewear / sweatshirts / graphic tees | Lifestyle | 43 | 10 |
| Scrub caps | Accessories | 38 | 5 |
| Sydney scrub jacket / vest | Outerwear | 33 | 35 |
| Lab coat / white coat | Lab coats | 30 | 8 |
| Tote bags | Accessories | 30 | 10 |
| FIGS x New Balance / sneakers | Footwear | 20 | 14 |
| On-Shift High Pile Fleece Bomber | Outerwear | 17 | 6 |
| On-Shift ContourKnit jacket | Outerwear | 17 | 10 |

These are named items. Generic "jacket/fleece/vest" mentions (310) and "underscrub" mentions (218) are counted in the category totals.

## Caveats

- **Small counts.** Most items have fewer than 50 mentions a year.
- **Talk is not revenue.** Outerwear and accessories get bought as gifts and talked about less than scrubs.
- **The brand filter is approximate.** Some non-FIGS jackets and socks still slip through.
- **4Q26 is partial** (through Nov 27).

## Files (`output/`)

- `chart_nonscrub_quarterly.png`: quarterly mentions by category, with 4Q25 highlighted.
- `chart_nonscrub_items.png`: the top named items over the last 12 months compared with the 12 before.
- `nonscrub_quarterly.csv`, `nonscrub_ranked.csv`, `nonscrub_quotes.csv`.

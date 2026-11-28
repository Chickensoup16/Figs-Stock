# FIGS Reddit scrape

Tests which of management's 4Q25 explanations for the FIGS reacceleration show up in what clinicians say on Reddit. Baseline is Mar–Aug 2025, the inflection is Sep–Dec 2025, and the "after" period runs from Jan 2026 on.

## Status

**Interim results are in `WRITEUP.md` (memo) and `output/`.** They cover the r/Figsscrubs full history and FIGS posts in the 30 clinician subreddits. Clinician-subreddit comments and competitor-only posts were still being pulled at the time of writing.

**2022–2026 history** (`analyze_history.py` → `output/history_*.csv`, `chart_history.png`, `chart_black_friday.png`): r/Figsscrubs from Jan 2022 in full, plus FIGS posts in the 13 clinician subreddits whose Jan 2022–Feb 2025 pull has finished (`data/figs_reddit_2022_clin.csv`, rebuilt from the raw cache). The remaining 17 subreddits are still being pulled; `./run_pull.sh` resumes from the cache.


The code is written and tested offline. **No real data has been pulled yet.** Tested from a cloud container (Nov 27, 2026):
- **Arctic Shift** works but rate-limits by query cost. From the shared cloud address it soon refused every request, so run the scrape from your own machine.
- **PullPush** refuses automated clients ("does not provide free scraping resources for agents").
- **Reddit's** unauthenticated JSON returns 403 to scripts.

Arctic Shift is therefore the only source. Comment search times out on month-long windows, so comments are pulled week by week, and any window that still times out is split in half. Nothing under `tests/` is real Reddit data.

## Run

```bash
pip install -r requirements.txt

# 1. Brand subreddit: r/Figsscrubs (~10.6k members, "all things FIGS"), already in BRAND_SUBS.

# 2. Pull. Expect a few hours for 30 subs x 14 terms x 2 kinds x 21 months at ~1 request/sec.
python3 pull_figs_reddit.py --start 2025-03-01 --end 2026-11-28 --out data/figs_reddit.csv \
    --competitors --competitor-posts-only --volume
#    Quick first pass: add --no-comments, or drop --competitors.
#    Re-running is safe and cheap: every response is cached in data/raw/. To refill recent months
#    later (the archives backfill), add --refresh-after 2026-10-01.
#    If Arctic Shift has gaps, use --source both to add PullPush.

# 3. Analyse.
python3 analyze_figs.py --csv data/figs_reddit.csv --outdir output

# Offline test (synthetic data, fake API):
python3 tests/test_pipeline.py
```

## What the scraper does (changes from the original script)

- **Brand subreddit is r/Figsscrubs**, pulled in full (posts and comments, no keyword).
- **Arctic Shift is the primary source** (`--source arctic|pullpush|both`). PullPush has been unreliable. Arctic Shift searches posts by keyword on title and selftext, and comments by full-text search on the body.
- Requests are made **one calendar month at a time**, 100 results per page, walking forward on `created_utc`. When several items share the same second, the next page moves forward and duplicates are removed by id, so nothing is skipped or stuck in a loop.
- **Every raw response is saved** as `data/raw/<source>/<xx>/<sha1>.json`, with the request URL stored inside. Re-runs read from this cache.
- **Competitor terms** (`--competitors`) are pulled the same way, so share of voice is not limited to threads that already mention FIGS.
- **Subreddit volume** (`--volume`) uses Arctic Shift's `/api/time_series` to get each subreddit's total posts and comments per month. FIGS mentions can then be normalised per 10k comments. That endpoint's response format is undocumented, so the parser accepts several shapes. Check that `data/figs_reddit_sub_volume.csv` is non-empty after the first run.
- Rate limits are respected: 429 responses wait for `X-RateLimit-Reset`, and there is a 1–2 s pause between live calls. The User-Agent is generic.
- Also writes `<out>_coverage.csv`: rows per month, per source and per kind.

## What the analysis produces (`output/`)

| File | What |
|---|---|
| `monthly_counts.csv`, `chart_monthly_volume.png` (+ `_normalized`) | FIGS posts and comments per month, with Sep–Dec 2025 shaded; per-10k normalisation when volume data exists |
| `monthly_by_subreddit.csv` | FIGS mentions per subreddit per month |
| `share_of_voice.csv` | Monthly mentions and share: FIGS vs Fabletics, Mandala, Jaanuu, Cherokee, Barco/Grey's, Dickies, UA, Lululemon, Healing Hands, Medelita (clinician subreddits only) |
| `themes_monthly.csv`, `themes_period.csv`, `chart_theme_mix.png` | Hypothesis keyword groups, as % of FIGS rows, by month and by period |
| `distinctive_terms.csv` | Unigrams and bigrams most characteristic of Sep–Dec 2025 vs Mar–Aug 2025 (log-odds with an informative Dirichlet prior) |
| `sentiment_monthly.csv` | VADER compound score: mean, % positive, % negative |
| `top_posts_by_month.csv` | Top 10 upvoted FIGS posts per month, Aug 2025 – Jan 2026, with permalinks |
| `quote_candidates.csv` | Top-scored Sep–Dec 2025 snippets per theme, to choose the 15–20 quotes from |
| `coverage_by_month.csv` | Rows per month and source; flags any month below 50% of its trailing 6-month median |
| `fruit_check.csv` | Rows dropped as the fruit, to check by eye |
| `findings.md` | All headline numbers in one place, for the write-up |
| `colors_*`, `styles_*`, `chart_colors.png`, `chart_styles.png` | Most-discussed colors and styles, recent vs prior (`analyze_colors_styles.py`; write-up in `COLORS_STYLES.md`) |

## Caveats built in

- **Fruit filter.** A row is dropped if it has food context ("fig jam", "dried figs", "prosciutto", and so on) and no scrubs or clinical words. Dropped rows go to `fruit_check.csv` so they can be checked.
- **Archive coverage.** Archive coverage of recent months can be incomplete. Read `coverage_by_month.csv` before treating a dip as a decline.
- **"Grey's Anatomy."** The phrase usually means the TV show. It only counts as Barco when it sits next to a scrubs word.
- **Who posts.** Reddit skews toward nurses and students. The physician theme is reported, not reweighted.

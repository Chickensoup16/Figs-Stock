#!/usr/bin/env bash
# Runs the pulls in priority order under one rate limit. Safe to re-run: cached responses are reused.
# The --end dates are pinned so cache keys stay stable across days.
set -u
cd "$(dirname "$0")"
mkdir -p logs data
# 1. History Jan 2022 - Feb 2025: brand sub in full + FIGS posts in clinician subs + volume
python3 -u pull_figs_reddit.py --start 2022-01-01 --end 2025-03-01 --out data/figs_reddit_2022.csv \
    --skip-post-only --volume --stop-after-stage1 >> logs/pull2022.log 2>&1
# 2. Mar 2025 - Nov 2026: all stages (comments, competitor posts, heavy subs last)
python3 -u pull_figs_reddit.py --start 2025-03-01 --end 2026-11-28 --out data/figs_reddit.csv \
    --competitors --competitor-posts-only --skip-post-only --volume >> logs/pull.log 2>&1

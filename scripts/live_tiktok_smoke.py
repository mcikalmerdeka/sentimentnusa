"""Run one real TikTok scrape and analysis with exactly five comments.

Usage:
    uv run python scripts/live_tiktok_smoke.py

Requires APIFY_TOKEN in .env. This spends a small amount of Apify credit
(approximately $0.03 at the time of writing).
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

VIDEO_URL = "https://www.tiktok.com/@bbcnewsindonesia/video/7715367108992929045"
LIMIT = 5


def main() -> int:
    from sentimentnusa.models import AnalysisRequest
    from sentimentnusa.pipeline import run_analysis
    from sentimentnusa.scraper import default_token

    token = default_token()
    if not token:
        print("APIFY_TOKEN is missing. Add it to .env for this local smoke test.")
        return 1

    request = AnalysisRequest(platform="tiktok", inputs=(VIDEO_URL,), limit=LIMIT)
    run = None
    for event in run_analysis(request, token=token):
        print(event.message)
        if event.run is not None:
            run = event.run

    if run is None:
        print("The analysis did not produce a run.")
        return 1

    print()
    print(f"Run: {run.title}")
    print(f"Comments analyzed: {run.summary.total}")
    for label in ("positive", "neutral", "negative"):
        print(f"  {label}: {run.summary.count(label)} ({run.summary.percentage(label):.1f}%)")
    print(f"Dominant: {run.summary.dominant}")
    print(f"Mean confidence: {run.summary.mean_confidence:.3f}")
    print(f"Duration: {run.duration_ms / 1000:.1f}s")
    if run.warnings:
        print("Warnings:")
        for warning in run.warnings:
            print(f"  - {warning}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

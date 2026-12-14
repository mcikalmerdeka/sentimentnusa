"""Small fakes shared by unit and AppTest coverage."""

from __future__ import annotations

import pandas as pd

from sentimentnusa.models import AnalysisRun, RunSummary, SentimentPrediction


def make_summary(total: int = 3, confidence: float = 0.9) -> RunSummary:
    positive = max(1, total // 2)
    neutral = max(0, total - positive - 1)
    negative = max(0, total - positive - neutral)
    counts = {"positive": positive, "neutral": neutral, "negative": negative}
    percentages = {key: round(value / total * 100, 2) if total else 0.0 for key, value in counts.items()}
    dominant = max(counts, key=counts.get) if total else None
    return RunSummary(
        total=total,
        counts=counts,
        percentages=percentages,
        dominant=dominant,
        mean_confidence=confidence,
    )


def make_run(
    run_id: str = "run-1",
    *,
    title: str = "TikTok · @example",
    platform: str = "tiktok",
    updated_at: str = "2026-12-13T10:00:00+00:00",
    total: int = 3,
    is_sample: bool = False,
) -> AnalysisRun:
    labels = ["positive", "neutral", "negative"]
    rows = [
        {
            "text": f"comment {index + 1}",
            "clean_text": f"comment {index + 1}",
            "sentiment": labels[index % 3],
            "confidence": 0.9,
            "platform": platform,
            "author": f"user{index + 1}",
            "created_at": "2026-12-13T09:00:00+00:00",
            "likes": index,
            "url": f"https://example.com/{index + 1}",
            "comment_id": f"c{index + 1}",
        }
        for index in range(total)
    ]
    return AnalysisRun(
        id=run_id,
        title=title,
        platform=platform,
        source_label="@example",
        requested=total,
        df=pd.DataFrame(rows),
        raw_items=tuple({"text": row["text"]} for row in rows),
        summary=make_summary(total),
        warnings=(),
        parameters={"platform": platform},
        created_at=updated_at,
        updated_at=updated_at,
        duration_ms=1200,
        is_sample=is_sample,
    )


class FakeAnalyzer:
    def __init__(self, labels: tuple[str, ...] = ("positive", "neutral", "negative")) -> None:
        self.labels = labels
        self.calls = 0

    def analyze_texts(self, texts):
        self.calls += 1
        return [
            SentimentPrediction(label=self.labels[index % len(self.labels)], score=0.9)
            for index, _ in enumerate(texts)
        ]


class FakeScraper:
    def __init__(self, items=None, error: Exception | None = None) -> None:
        self.items = items or []
        self.error = error
        self.requests = []

    def scrape(self, request):
        self.requests.append(request)
        if self.error:
            raise self.error
        return list(self.items)

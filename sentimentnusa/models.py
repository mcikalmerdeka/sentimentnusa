"""Typed contracts shared by the pipeline, session, and UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

import pandas as pd

from .config import DEFAULT_X_QUERY_TYPE, SENTIMENTS


@dataclass(frozen=True)
class AnalysisRequest:
    """One user request to scrape and analyze a platform."""

    platform: str
    inputs: tuple[str, ...]
    limit: int
    include_replies: bool = False
    x_query_type: str = DEFAULT_X_QUERY_TYPE
    is_sample: bool = False


@dataclass(frozen=True)
class SentimentPrediction:
    """One model prediction."""

    label: str
    score: float


@dataclass(frozen=True)
class RunSummary:
    """Sentiment counts, percentages, and confidence for one run."""

    total: int
    counts: Mapping[str, int]
    percentages: Mapping[str, float]
    dominant: str | None
    mean_confidence: float

    def count(self, sentiment: str) -> int:
        return int(self.counts.get(sentiment, 0))

    def percentage(self, sentiment: str) -> float:
        return float(self.percentages.get(sentiment, 0.0))


@dataclass
class AnalysisRun:
    """A completed analysis stored in session state."""

    id: str
    title: str
    platform: str
    source_label: str
    requested: int
    df: pd.DataFrame
    raw_items: tuple[dict[str, Any], ...]
    summary: RunSummary
    warnings: tuple[str, ...] = ()
    parameters: dict[str, Any] = field(default_factory=dict)
    created_at: str = ""
    updated_at: str = ""
    duration_ms: int = 0
    is_sample: bool = False

    @property
    def count(self) -> int:
        return len(self.df)


@dataclass(frozen=True)
class PipelineEvent:
    """A progress event emitted while an analysis runs."""

    stage: str
    message: str
    fraction: float | None = None
    run: AnalysisRun | None = None


def empty_summary() -> RunSummary:
    """Return a zeroed summary with every sentiment label present."""
    return RunSummary(
        total=0,
        counts={label: 0 for label in SENTIMENTS},
        percentages={label: 0.0 for label in SENTIMENTS},
        dominant=None,
        mean_confidence=0.0,
    )

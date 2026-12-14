"""Analysis orchestration with progress events."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Callable, Iterator
from urllib.parse import urlparse
from uuid import uuid4

import pandas as pd

from .analyzer import SentimentAnalyzer
from .config import SENTIMENTS, get_platform
from .errors import AnalysisError
from .models import AnalysisRequest, AnalysisRun, PipelineEvent, RunSummary
from .normalize import normalize_items, result_columns
from .preprocess import preprocess_dataframe
from .sample import SAMPLE_TITLE, build_sample_dataframe
from .scraper import ApifyScraper


def summarize_dataframe(df: pd.DataFrame) -> RunSummary:
    """Compute counts, shares, dominant sentiment, and mean confidence."""
    total = len(df)
    counts = {label: int((df["sentiment"] == label).sum()) for label in SENTIMENTS}
    percentages = {
        label: round((counts[label] / total) * 100, 2) if total else 0.0
        for label in SENTIMENTS
    }
    dominant = max(SENTIMENTS, key=lambda label: counts[label]) if total else None
    mean_confidence = round(float(df["confidence"].mean()), 4) if total else 0.0
    return RunSummary(
        total=total,
        counts=counts,
        percentages=percentages,
        dominant=dominant,
        mean_confidence=mean_confidence,
    )


def _source_label(request: AnalysisRequest) -> str:
    if request.is_sample:
        return "Bundled demo"
    first = request.inputs[0] if request.inputs else ""
    if get_platform(request.platform).input_kind == "keywords":
        return first[:42]
    path_parts = [part for part in urlparse(first).path.split("/") if part]
    if request.platform == "tiktok":
        handle = next((part for part in path_parts if part.startswith("@")), None)
        if handle:
            return handle
    if path_parts:
        return "/".join(path_parts[-2:])[:42]
    return first[:42]


def make_title(request: AnalysisRequest, count: int) -> str:
    if request.is_sample:
        return SAMPLE_TITLE
    spec = get_platform(request.platform)
    label = _source_label(request)
    if len(request.inputs) > 1:
        label = f"{len(request.inputs)} inputs"
    return f"{spec.label} · {label}" if label else f"{spec.label} · {count} comments"


def _build_run(
    request: AnalysisRequest,
    df: pd.DataFrame,
    raw_items: tuple[dict, ...],
    warnings: tuple[str, ...],
    started: float,
) -> AnalysisRun:
    now = datetime.now(timezone.utc).isoformat()
    return AnalysisRun(
        id=uuid4().hex,
        title=make_title(request, len(df)),
        platform=request.platform,
        source_label=_source_label(request),
        requested=request.limit,
        df=df[result_columns()],
        raw_items=raw_items,
        summary=summarize_dataframe(df),
        warnings=warnings,
        parameters={
            "platform": request.platform,
            "inputs": list(request.inputs),
            "limit": request.limit,
            "include_replies": request.include_replies,
            "x_query_type": request.x_query_type,
        },
        created_at=now,
        updated_at=now,
        duration_ms=int((time.perf_counter() - started) * 1000),
        is_sample=request.is_sample,
    )


def _analyze_frame(
    request: AnalysisRequest,
    df: pd.DataFrame,
    warnings: tuple[str, ...],
    started: float,
    analyzer: object,
    raw_items: tuple[dict, ...],
) -> AnalysisRun:
    predictions = analyzer.analyze_texts(df["clean_text"].tolist())
    if len(predictions) != len(df):
        raise AnalysisError("The model returned an unexpected number of predictions.")
    df = df.copy()
    df["sentiment"] = [prediction.label for prediction in predictions]
    df["confidence"] = [prediction.score for prediction in predictions]
    return _build_run(request, df, raw_items, warnings, started)


def run_analysis(
    request: AnalysisRequest,
    *,
    token: str | None = None,
    scraper: object | None = None,
    analyzer: object | None = None,
    analyzer_factory: Callable[[], object] | None = None,
) -> Iterator[PipelineEvent]:
    """Yield progress events and finish with a completed AnalysisRun."""
    started = time.perf_counter()
    yield PipelineEvent("validate", "Checking inputs and token…", 0.05)

    active_scraper = scraper or ApifyScraper(token)
    yield PipelineEvent("scrape", f"Scraping {get_platform(request.platform).label} comments…", 0.12)
    raw_items = tuple(active_scraper.scrape(request))
    yield PipelineEvent("scrape", f"Fetched {len(raw_items)} raw items", 0.3)

    df, warnings = normalize_items(request.platform, raw_items)
    if df.empty:
        raise AnalysisError(
            "The actor returned no usable comments. Try a public post with comments enabled."
        )

    df, stats = preprocess_dataframe(df)
    extra_warnings = list(warnings)
    if stats["dropped_empty"]:
        extra_warnings.append(f"Dropped {stats['dropped_empty']} comments that were empty after cleaning.")
    if stats["dropped_duplicates"]:
        extra_warnings.append(f"Dropped {stats['dropped_duplicates']} duplicate comments.")
    if df.empty:
        raise AnalysisError("No usable comments remained after text cleaning.")

    active_analyzer = analyzer
    if active_analyzer is None:
        yield PipelineEvent(
            "model",
            "Loading the Indonesian sentiment model (first run only)…",
            0.45,
        )
        active_analyzer = analyzer_factory() if analyzer_factory else SentimentAnalyzer()

    yield PipelineEvent("analyze", f"Analyzing {len(df)} comments…", 0.55)
    run = _analyze_frame(request, df, tuple(extra_warnings), started, active_analyzer, raw_items)
    yield PipelineEvent("complete", "Analysis complete", 1.0, run=run)


def run_sample(
    *,
    analyzer: object | None = None,
    analyzer_factory: Callable[[], object] | None = None,
) -> Iterator[PipelineEvent]:
    """Run the bundled sample through the real model, without Apify."""
    started = time.perf_counter()
    request = AnalysisRequest(platform="sample", inputs=(), limit=25, is_sample=True)
    yield PipelineEvent("validate", "Loading sample comments…", 0.05)

    sample_frame = build_sample_dataframe()
    raw_items = tuple(sample_frame.to_dict(orient="records"))
    df, warnings = normalize_items("sample", raw_items)
    df, stats = preprocess_dataframe(df)
    extra_warnings = list(warnings)
    if stats["dropped_empty"] or stats["dropped_duplicates"]:
        extra_warnings.append(
            f"Removed {stats['dropped_empty']} empty and {stats['dropped_duplicates']} duplicate sample comments."
        )

    active_analyzer = analyzer
    if active_analyzer is None:
        yield PipelineEvent(
            "model",
            "Loading the Indonesian sentiment model (first run only)…",
            0.3,
        )
        active_analyzer = analyzer_factory() if analyzer_factory else SentimentAnalyzer()

    yield PipelineEvent("analyze", f"Analyzing {len(df)} sample comments…", 0.4)
    run = _analyze_frame(request, df, tuple(extra_warnings), started, active_analyzer, raw_items)
    yield PipelineEvent("complete", "Sample analysis complete", 1.0, run=run)

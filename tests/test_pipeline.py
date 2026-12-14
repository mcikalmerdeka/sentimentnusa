import pandas as pd
import pytest

from sentimentnusa.errors import AnalysisError
from sentimentnusa.models import AnalysisRequest
from sentimentnusa.pipeline import run_analysis, run_sample, summarize_dataframe
from tests.fakes import FakeAnalyzer, FakeScraper


def _items():
    return [
        {"text": "Bagus banget", "uniqueId": "a", "diggCount": "3", "cid": "1"},
        {"text": "Jelek sekali", "uniqueId": "b", "diggCount": "1", "cid": "2"},
        {"errorCode": "POST_NOT_FOUND_OR_PRIVATE", "error": "gone"},
    ]


def test_summarize_dataframe_always_includes_all_labels():
    df = pd.DataFrame(
        {
            "sentiment": ["positive", "positive", "negative"],
            "confidence": [0.9, 0.8, 0.7],
        }
    )
    summary = summarize_dataframe(df)
    assert summary.total == 3
    assert summary.count("neutral") == 0
    assert summary.dominant == "positive"
    assert summary.percentage("positive") == pytest.approx(66.67)
    assert summary.mean_confidence == pytest.approx(0.8)


def test_run_analysis_emits_events_and_finishes_with_run():
    request = AnalysisRequest(
        platform="tiktok",
        inputs=("https://www.tiktok.com/@u/video/1",),
        limit=10,
    )
    events = list(
        run_analysis(
            request,
            scraper=FakeScraper(_items()),
            analyzer=FakeAnalyzer(),
        )
    )

    assert events[0].stage == "validate"
    assert events[-1].stage == "complete"
    run = events[-1].run
    assert run is not None
    assert run.summary.total == 2
    assert run.raw_items
    assert run.warnings
    assert run.df["clean_text"].tolist() == ["bagus banget", "jelek sekali"]
    assert set(run.df["sentiment"]) == {"positive", "neutral"}


def test_run_analysis_rejects_an_empty_dataset():
    request = AnalysisRequest(
        platform="tiktok",
        inputs=("https://www.tiktok.com/@u/video/1",),
        limit=10,
    )
    with pytest.raises(AnalysisError):
        list(run_analysis(request, scraper=FakeScraper([]), analyzer=FakeAnalyzer()))


def test_run_analysis_propagates_analyzer_failure():
    request = AnalysisRequest(
        platform="tiktok",
        inputs=("https://www.tiktok.com/@u/video/1",),
        limit=10,
    )

    class BrokenAnalyzer:
        def analyze_texts(self, texts):
            raise AnalysisError("model down")

    with pytest.raises(AnalysisError):
        list(run_analysis(request, scraper=FakeScraper(_items()), analyzer=BrokenAnalyzer()))


def test_run_analysis_emits_a_model_loading_stage_when_resolving_the_model():
    request = AnalysisRequest(
        platform="tiktok",
        inputs=("https://www.tiktok.com/@u/video/1",),
        limit=10,
    )
    events = list(
        run_analysis(
            request,
            scraper=FakeScraper(_items()),
            analyzer_factory=lambda: FakeAnalyzer(),
        )
    )

    assert any(event.stage == "model" for event in events)


def test_sample_run_uses_bundled_comments():
    events = list(run_sample(analyzer=FakeAnalyzer()))
    run = events[-1].run
    assert run is not None
    assert run.is_sample
    assert run.summary.total == 25
    assert run.title.startswith("Sample")
    assert len(run.raw_items) == 25

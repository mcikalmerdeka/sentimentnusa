from types import SimpleNamespace

import pytest

from sentimentnusa.analyzer import SentimentAnalyzer
from sentimentnusa.errors import AnalysisError, ModelLoadError


class FakeClassifier:
    def __init__(self, labels, id2label=None):
        self.labels = labels
        self.calls = []
        self.model = SimpleNamespace(config=SimpleNamespace(id2label=id2label or {}))

    def __call__(self, texts, **kwargs):
        self.calls.append(list(texts))
        return [
            {"label": self.labels[index % len(self.labels)], "score": 0.75}
            for index, _ in enumerate(texts)
        ]


def test_analyze_texts_normalizes_labels_and_keeps_empty_texts_neutral():
    classifier = FakeClassifier(["positive", "NEGATIVE", "neutral"])
    analyzer = SentimentAnalyzer(classifier=classifier)

    predictions = analyzer.analyze_texts(["bagus", "", "jelek", "biasa"])

    assert [item.label for item in predictions] == ["positive", "neutral", "negative", "neutral"]
    assert predictions[1].score == 0.0
    assert classifier.calls == [["bagus", "jelek", "biasa"]]


def test_analyze_texts_maps_label_index_through_id2label():
    classifier = FakeClassifier(["LABEL_0", "LABEL_1"], id2label={0: "negative", 1: "positive"})
    analyzer = SentimentAnalyzer(classifier=classifier)

    predictions = analyzer.analyze_texts(["jelek", "bagus"])

    assert [item.label for item in predictions] == ["negative", "positive"]


def test_unknown_label_is_an_error_not_a_silent_neutral():
    analyzer = SentimentAnalyzer(classifier=FakeClassifier(["mystery"]))
    with pytest.raises(AnalysisError):
        analyzer.analyze_texts(["teks"])


def test_classifier_failure_is_an_analysis_error():
    class Broken:
        model = SimpleNamespace(config=SimpleNamespace(id2label={}))

        def __call__(self, texts, **kwargs):
            raise RuntimeError("boom")

    analyzer = SentimentAnalyzer(classifier=Broken())
    with pytest.raises(AnalysisError):
        analyzer.analyze_texts(["teks"])


def test_model_load_failure_raises_model_load_error():
    def fail(*args, **kwargs):
        raise RuntimeError("no network")

    analyzer = SentimentAnalyzer(pipeline_factory=fail)
    with pytest.raises(ModelLoadError):
        analyzer.analyze_texts(["teks"])

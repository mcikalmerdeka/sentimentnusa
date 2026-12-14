import pandas as pd

from sentimentnusa.filters import filter_comments


def _frame():
    return pd.DataFrame(
        {
            "text": ["Bagus (sekali)", "c++ error", "[tag] komentar", "biasa"],
            "author": ["user_a", "user_b", "user_c", "user_d"],
            "sentiment": ["positive", "negative", "neutral", "neutral"],
            "confidence": [0.9, 0.8, 0.7, 0.6],
        }
    )


def test_search_treats_metacharacters_literally():
    for query in ("(", "[", "c++"):
        result = filter_comments(_frame(), query=query)
        assert len(result) == 1
        assert query in result.iloc[0]["text"]


def test_filter_by_sentiment_and_confidence():
    result = filter_comments(_frame(), sentiment="neutral", min_confidence=0.65)
    assert result["text"].tolist() == ["[tag] komentar"]

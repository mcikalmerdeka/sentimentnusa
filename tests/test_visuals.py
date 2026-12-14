from sentimentnusa.visuals import wordcloud_bytes


def test_wordcloud_returns_none_when_all_tokens_are_stopwords():
    assert wordcloud_bytes(("tidak sih aja kan dong",), "neutral") is None

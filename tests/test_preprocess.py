import pandas as pd

from sentimentnusa.preprocess import (
    clean_text,
    collapse_repeats,
    preprocess_dataframe,
    preprocess_text,
)


def test_clean_text_removes_urls_mentions_and_symbols():
    assert clean_text("Halo @user!!! Cek https://contoh.id #seru") == "halo cek seru"


def test_collapse_repeats_only_collapses_three_or_more():
    assert collapse_repeats("bagusss bangettt mantapp") == "bagus banget mantapp"


def test_preprocess_text_expands_slang_and_handles_none():
    assert preprocess_text("gk bgt bagusss") == "tidak banget bagus"
    assert preprocess_text(None) == ""


def test_preprocess_dataframe_keeps_metadata_and_drops_empty_duplicates():
    frame = pd.DataFrame(
        {
            "text": ["Bagus banget", "Bagus banget", "!!!", "Jelek"],
            "author": ["a", "b", "c", "d"],
            "likes": [1, 2, 3, 4],
        }
    )
    result, stats = preprocess_dataframe(frame)
    assert result["author"].tolist() == ["a", "d"]
    assert result["clean_text"].tolist() == ["bagus banget", "jelek"]
    assert stats["dropped_empty"] == 1
    assert stats["dropped_duplicates"] == 1
    assert stats["kept"] == 2

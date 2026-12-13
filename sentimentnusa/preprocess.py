"""Indonesian text cleaning and slang normalization."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

NORMALIZATION_DICT = {
    "gk": "tidak",
    "ga": "tidak",
    "gak": "tidak",
    "nggak": "tidak",
    "tdk": "tidak",
    "tdak": "tidak",
    "bgt": "banget",
    "bgtt": "banget",
    "bgus": "bagus",
    "bgs": "bagus",
    "baguss": "bagus",
    "dg": "dengan",
    "dgn": "dengan",
    "krn": "karena",
    "karna": "karena",
    "bs": "bisa",
    "jg": "juga",
    "jga": "juga",
    "sdh": "sudah",
    "udh": "sudah",
    "udah": "sudah",
    "sy": "saya",
    "syaa": "saya",
    "aq": "aku",
    "gwe": "aku",
    "gua": "aku",
    "gw": "aku",
    "km": "kamu",
    "kmu": "kamu",
    "loe": "kamu",
    "lo": "kamu",
    "lu": "kamu",
}

WORDCLOUD_STOPWORDS = {
    "yang", "yg", "di", "dan", "itu", "ini", "ada", "ke", "dari", "adalah",
    "untuk", "dengan", "dg", "dgn", "oleh", "pada", "atau", "karena", "jika",
    "jadi", "akan", "bisa", "sudah", "saya", "aku", "kamu", "dia", "kita",
    "mereka", "nya", "lah", "sih", "kan", "dong", "aja", "saja", "juga",
    "banget", "bgt", "gak", "ga", "tidak", "nggak", "the", "and", "this",
    "that", "with", "for", "you", "are", "tapi", "kalau", "masih", "sama",
}


def clean_text(text: str) -> str:
    """Lowercase, remove URLs/mentions/hashtags, and keep alphabetic words."""
    if not isinstance(text, str):
        text = str(text)
    text = text.lower()
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    text = re.sub(r"@\w+", " ", text)
    text = re.sub(r"#", " ", text)
    text = re.sub(r"[^a-zA-Z\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def collapse_repeats(text: str) -> str:
    """Collapse three or more repeated characters ("bagusss" -> "bagus")."""
    return re.sub(r"(.)\1{2,}", r"\1", text)


def normalize_slang(text: str) -> str:
    """Replace common Indonesian internet slang with standard forms."""
    return " ".join(NORMALIZATION_DICT.get(word, word) for word in text.split())


def preprocess_text(text: Any) -> str:
    """Apply the full cleaning pipeline to one comment."""
    if not isinstance(text, str) or not text.strip():
        return ""
    cleaned = clean_text(text)
    cleaned = collapse_repeats(cleaned)
    return normalize_slang(cleaned).strip()


def preprocess_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Add clean_text, drop empty/duplicate comments, and keep metadata."""
    frame = df.copy()
    if frame.empty:
        return frame, {"dropped_empty": 0, "dropped_duplicates": 0, "kept": 0}

    frame["clean_text"] = frame["text"].map(preprocess_text)
    before = len(frame)
    frame = frame[frame["clean_text"].str.len() > 0]
    dropped_empty = before - len(frame)

    before = len(frame)
    frame = frame.drop_duplicates(subset=["text"], keep="first")
    dropped_duplicates = before - len(frame)

    frame = frame.reset_index(drop=True)
    return frame, {
        "dropped_empty": int(dropped_empty),
        "dropped_duplicates": int(dropped_duplicates),
        "kept": len(frame),
    }

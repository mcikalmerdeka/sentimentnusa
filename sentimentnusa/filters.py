"""Pure comment filtering used by the Analyze dashboard."""

from __future__ import annotations

import pandas as pd

from .config import SENTIMENTS


def filter_comments(
    df: pd.DataFrame,
    *,
    sentiment: str = "All",
    query: str = "",
    min_confidence: float = 0.0,
) -> pd.DataFrame:
    """Filter comments by sentiment, literal text/author search, and confidence."""
    frame = df
    if sentiment in SENTIMENTS:
        frame = frame[frame["sentiment"] == sentiment]

    search = str(query).strip()
    if search:
        text_match = frame["text"].str.contains(search, case=False, na=False, regex=False)
        author_match = frame["author"].str.contains(search, case=False, na=False, regex=False)
        frame = frame[text_match | author_match]

    if min_confidence > 0:
        frame = frame[frame["confidence"] >= min_confidence]
    return frame

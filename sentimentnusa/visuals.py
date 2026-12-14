"""Chart data and lazy word-cloud rendering."""

from __future__ import annotations

import io

import altair as alt
import pandas as pd
import streamlit as st

from .config import SENTIMENT_COLORS, SENTIMENTS
from .models import RunSummary
from .preprocess import WORDCLOUD_STOPWORDS

_SENTIMENT_COLORMAPS = {
    "positive": "Greens",
    "negative": "Reds",
    "neutral": "Blues",
}


def chart_dataframe(summary: RunSummary) -> pd.DataFrame:
    """Return ordered chart data with readable sentiment labels."""
    return pd.DataFrame(
        {
            "Sentiment": [label.title() for label in SENTIMENTS],
            "Count": [summary.count(label) for label in SENTIMENTS],
        }
    )


def sentiment_chart(summary: RunSummary) -> alt.Chart:
    """Build a sentiment-coded horizontal bar chart."""
    labels = [label.title() for label in SENTIMENTS]
    colors = [SENTIMENT_COLORS[label] for label in SENTIMENTS]
    frame = chart_dataframe(summary)
    return (
        alt.Chart(frame)
        .mark_bar(cornerRadius=4)
        .encode(
            y=alt.Y("Sentiment:N", sort=labels, title=None),
            x=alt.X("Count:Q", title="Comments", axis=alt.Axis(tickMinStep=1)),
            color=alt.Color(
                "Sentiment:N",
                scale=alt.Scale(domain=labels, range=colors),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("Sentiment:N"),
                alt.Tooltip("Count:Q", format=","),
            ],
        )
        .properties(height=240)
    )


def wordcloud_texts(df: pd.DataFrame, sentiment: str) -> tuple[str, ...]:
    """Collect cleaned comments for one sentiment as a hashable tuple."""
    if "sentiment" not in df.columns or "clean_text" not in df.columns:
        return ()
    values = df.loc[df["sentiment"] == sentiment, "clean_text"].dropna().astype(str)
    return tuple(value for value in values if value.strip())


@st.cache_data(show_spinner=False)
def wordcloud_bytes(texts: tuple[str, ...], sentiment: str) -> bytes | None:
    """Render one word cloud to PNG bytes; cached by text tuple and sentiment."""
    text = " ".join(texts).strip()
    if not text:
        return None

    from wordcloud import WordCloud

    try:
        cloud = WordCloud(
            width=900,
            height=420,
            background_color="white",
            colormap=_SENTIMENT_COLORMAPS.get(sentiment, "viridis"),
            stopwords=WORDCLOUD_STOPWORDS,
            max_words=120,
            random_state=42,
        ).generate(text)
    except ValueError:
        # Every token was a stopword; the UI renders its empty state.
        return None
    image = cloud.to_image()
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()

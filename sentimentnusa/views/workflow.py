"""How it works: pipeline, inputs, model, costs, and limitations."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from sentimentnusa.config import PLATFORMS, SENTIMENT_MODEL


def render() -> None:
    """Render the explanatory page."""
    st.title("How SentimentNusa works")
    st.caption("A short, inspectable pipeline from public comments to a sentiment readout.")

    st.subheader("The pipeline")
    stages = [
        ("1. Collect", "Apify actors collect public comments or search results for the platform you choose."),
        ("2. Curate", "Each platform's fields are mapped to a common comment schema with author, time, likes, and URL."),
        ("3. Clean", "URLs, mentions, hashtags, punctuation, and repeated characters are normalized; common slang is expanded."),
        ("4. Classify", "The Indonesian RoBERTa model scores each comment as positive, neutral, or negative."),
        ("5. Summarize", "Counts, shares, confidence, word clouds, filters, and exports are generated from the scored comments."),
    ]
    columns = st.columns(5)
    for column, (title, body) in zip(columns, stages):
        with column.container(border=True):
            st.markdown(f"**{title}**")
            st.caption(body)

    st.subheader("Platforms and inputs")
    platform_rows = [
        {
            "Platform": spec.label,
            "Input": "Post URLs" if spec.input_kind == "urls" else "Search keywords",
            "Minimum results": spec.min_results,
            "Replies": "Yes" if spec.supports_replies else "No",
            "Example": spec.placeholder,
        }
        for spec in PLATFORMS.values()
    ]
    st.dataframe(pd.DataFrame(platform_rows), hide_index=True, width="stretch")
    st.caption("Up to five inputs can be analyzed in one run. X's actor requires at least 20 results.")

    st.subheader("Model")
    st.markdown(
        f"**{SENTIMENT_MODEL}** is a RoBERTa classifier fine-tuned on Indonesian text. "
        "It runs locally on CPU, so the first analysis downloads the model once per "
        "running app. Confidence is shown for every comment and can be filtered in the "
        "Comments tab."
    )

    st.subheader("Costs and privacy")
    st.markdown(
        "- Apify bills per scraped result. The form shows the requested result count before you run.\n"
        "- Your Apify token is entered per visitor, kept only in this browser session, "
        "and never written to the run history or logs.\n"
        "- Only public comments are collected. Login-walled, private, or deleted posts may return nothing.\n"
        "- Analyses live in memory and reset when the browser session ends. Export anything you want to keep."
    )

    st.subheader("Limitations")
    st.markdown(
        "- Sentiment models make mistakes, especially with sarcasm, code-switching, and local slang.\n"
        "- Very large runs take longer on CPU; start with a small result limit.\n"
        "- Actor behavior can change when the underlying platform changes. Actor status and dataset errors are surfaced in the app."
    )

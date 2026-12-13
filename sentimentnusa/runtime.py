"""Streamlit-cached runtime resources."""

from __future__ import annotations

import streamlit as st


@st.cache_resource(show_spinner=False)
def get_analyzer():
    """Load and cache the sentiment analyzer for this server process."""
    from .analyzer import SentimentAnalyzer

    return SentimentAnalyzer()

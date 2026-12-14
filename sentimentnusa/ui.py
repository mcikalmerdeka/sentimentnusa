"""Shared, presentation-only Streamlit helpers."""

from __future__ import annotations

from datetime import datetime

import streamlit as st

from .config import PLATFORMS, SENTIMENT_LABELS
from .models import AnalysisRun, RunSummary


def format_duration(milliseconds: int) -> str:
    if milliseconds < 1000:
        return f"{milliseconds} ms"
    seconds = milliseconds / 1000
    if seconds < 60:
        return f"{seconds:.1f} s"
    minutes = int(seconds // 60)
    remainder = int(seconds % 60)
    return f"{minutes}m {remainder}s"


def format_timestamp(value: str) -> str:
    if not value:
        return "—"
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return stamp.strftime("%d %b %Y, %H:%M UTC")
    except ValueError:
        return value


def render_metric_cards(summary: RunSummary) -> None:
    total, positive, neutral, negative = st.columns(4)
    cards = [
        (total, "Comments analyzed", f"{summary.total:,}", "After cleaning and deduplication"),
        (
            positive,
            "Positive",
            f"{summary.count('positive'):,}",
            f"{summary.percentage('positive'):.1f}% of comments",
        ),
        (
            neutral,
            "Neutral",
            f"{summary.count('neutral'):,}",
            f"{summary.percentage('neutral'):.1f}% of comments",
        ),
        (
            negative,
            "Negative",
            f"{summary.count('negative'):,}",
            f"{summary.percentage('negative'):.1f}% of comments",
        ),
    ]
    for column, label, value, caption in cards:
        with column.container(border=True):
            st.metric(label, value)
            st.caption(caption)


def render_run_badges(run: AnalysisRun) -> None:
    platform = PLATFORMS.get(run.platform)
    label = "Sample" if run.is_sample else (platform.label if platform else run.platform.title())
    with st.container(horizontal=True, vertical_alignment="center"):
        st.badge(label, icon=":material/sell:", color="violet" if run.is_sample else "blue")
        st.badge(
            "Live run" if not run.is_sample else "Token-free demo",
            icon=":material/bolt:",
            color="green" if not run.is_sample else "gray",
        )
        st.badge(f"{run.count} comments", icon=":material/forum:", color="gray")
        st.badge(
            f"{format_duration(run.duration_ms)}",
            icon=":material/timer:",
            color="gray",
        )
        if run.warnings:
            st.badge(
                f"{len(run.warnings)} warnings",
                icon=":material/warning:",
                color="orange",
            )


def render_warnings(run: AnalysisRun) -> None:
    if not run.warnings:
        return
    with st.expander("Run warnings", icon=":material/warning:"):
        for warning in run.warnings:
            st.caption(f"• {warning}")


def render_error(exc: Exception, *, debug: bool = False, unexpected: bool = False) -> None:
    if unexpected:
        st.error(
            "Something went wrong while running the analysis. "
            "Your previous results are unchanged."
        )
    else:
        st.error(str(exc))
    if debug:
        with st.expander("Technical details"):
            st.exception(exc)


def dominant_sentence(summary: RunSummary) -> str:
    if not summary.total or not summary.dominant:
        return "No comments were available for this run."
    label = SENTIMENT_LABELS.get(summary.dominant, summary.dominant.title())
    return (
        f"**{label}** is the leading sentiment with "
        f"**{summary.percentage(summary.dominant):.1f}%** of {summary.total:,} comments."
    )

"""Analyze page: input form, run progress, and results dashboard."""

from __future__ import annotations

import logging

import pandas as pd
import streamlit as st

from sentimentnusa import exports, runtime, session, ui, visuals
from sentimentnusa.config import (
    MAX_RESULTS,
    PLATFORMS,
    SENTIMENT_LABELS,
    SENTIMENTS,
    X_QUERY_TYPES,
    is_debug,
)
from sentimentnusa.errors import SentimentNusaError
from sentimentnusa.filters import filter_comments
from sentimentnusa.models import AnalysisRequest, AnalysisRun
from sentimentnusa.pipeline import run_analysis, run_sample
from sentimentnusa.scraper import parse_inputs

logger = logging.getLogger(__name__)


def _platform_changed() -> None:
    """Keep input and limit state valid when the platform changes."""
    spec = PLATFORMS.get(st.session_state.get(session.PLATFORM, "tiktok"), PLATFORMS["tiktok"])
    session.clear_inputs()
    current = st.session_state.get(session.COMMENTS_LIMIT, spec.min_results)
    try:
        current = int(current)
    except (TypeError, ValueError):
        current = spec.min_results
    st.session_state[session.COMMENTS_LIMIT] = max(
        spec.min_results, min(current, MAX_RESULTS)
    )


def _consume(events, label: str) -> AnalysisRun | None:
    """Consume pipeline events inside one status panel."""
    result: AnalysisRun | None = None
    with st.status(label, expanded=True) as status:
        try:
            for event in events:
                status.update(label=event.message, state="running")
                if event.run is not None:
                    result = event.run
            status.update(label="Analysis complete", state="complete")
        except Exception:
            status.update(label="Analysis failed", state="error")
            raise
    return result


def _run_live(request: AnalysisRequest) -> None:
    token = str(st.session_state.get(session.APIFY_TOKEN, "")).strip()
    if not token:
        st.error(
            "Enter your Apify API token first. It is only kept in this browser session and is never logged."
        )
        return

    try:
        run = _consume(
            run_analysis(
                request,
                token=token,
                analyzer_factory=runtime.get_analyzer,
            ),
            "Starting analysis",
        )
    except SentimentNusaError as exc:
        ui.render_error(exc, debug=is_debug())
        return
    except Exception as exc:  # noqa: BLE001 - unexpected failures are logged and surfaced
        logger.exception("Unexpected analysis failure for %s", request.platform)
        ui.render_error(exc, debug=is_debug(), unexpected=True)
        return

    if run is None:
        st.error("The analysis did not return a result. Your previous results are unchanged.")
        return
    session.add_run(run)
    st.rerun()


def _run_sample() -> None:
    try:
        run = _consume(
            run_sample(analyzer_factory=runtime.get_analyzer),
            "Running the sample analysis",
        )
    except SentimentNusaError as exc:
        ui.render_error(exc, debug=is_debug())
        return
    except Exception as exc:  # noqa: BLE001 - unexpected failures are logged and surfaced
        logger.exception("Unexpected sample analysis failure")
        ui.render_error(exc, debug=is_debug(), unexpected=True)
        return

    if run is None:
        st.error("The sample analysis did not return a result.")
        return
    session.add_run(run)
    st.rerun()


def _render_empty_state() -> None:
    with st.container(border=True):
        st.subheader("Turn comments into a sentiment readout")
        st.markdown(
            "Paste a public post URL, choose how many comments to fetch, and get "
            "an Indonesian-language sentiment dashboard with exports you can share."
        )
        columns = st.columns(3)
        steps = [
            ("1. Scrape", "Apify pulls public comments from TikTok, Instagram, Facebook, or X."),
            ("2. Clean", "Slang, URLs, mentions, and repeated characters are normalized."),
            ("3. Score", "Indonesian RoBERTa labels each comment and reports confidence."),
        ]
        for column, (title, body) in zip(columns, steps):
            with column.container(border=True):
                st.markdown(f"**{title}**")
                st.caption(body)
        if st.button(
            "Try sample data",
            type="primary",
            icon=":material/play_arrow:",
            width="stretch",
            key="sample_button",
        ):
            st.session_state[session.PENDING_SAMPLE] = True
            st.rerun()
        st.caption(
            "The sample uses 25 bundled comments and the real sentiment model. "
            "No Apify token is needed."
        )


def _render_form(expanded: bool) -> None:
    with st.expander("Run an analysis", expanded=expanded, icon=":material/play_circle:"):
        st.segmented_control(
            "Platform",
            options=list(PLATFORMS),
            format_func=lambda key: PLATFORMS[key].label,
            key=session.PLATFORM,
            required=True,
            on_change=_platform_changed,
            help="X uses search keywords; the other platforms use public post URLs.",
            width="stretch",
        )
        spec = PLATFORMS[st.session_state[session.PLATFORM]]

        with st.form("analysis_form", border=False):
            st.text_area(
                spec.input_label,
                key=session.INPUTS,
                placeholder=spec.placeholder,
                height=110,
                help=(
                    "Separate up to five values with newlines or commas. "
                    "Tracking query strings are removed automatically."
                ),
            )
            limit_col, options_col = st.columns([2, 1])
            limit_label = "Results per keyword" if spec.key == "x" else "Results to fetch"
            limit_help = (
                "X applies this limit to each keyword. Five keywords can return "
                "up to five times this number."
                if spec.key == "x"
                else spec.cost_note
            )
            limit_col.slider(
                limit_label,
                min_value=spec.min_results,
                max_value=MAX_RESULTS,
                step=10 if spec.key == "x" else 5,
                key=session.COMMENTS_LIMIT,
                help=limit_help,
            )
            if spec.supports_replies:
                options_col.toggle(
                    "Include replies",
                    key=session.INCLUDE_REPLIES,
                    help="Replies can increase the number of billed results.",
                )
            else:
                options_col.caption(spec.cost_note)

            if spec.key == "x":
                st.segmented_control(
                    "Ranking",
                    options=list(X_QUERY_TYPES),
                    key=session.X_QUERY_TYPE,
                    required=True,
                    help="Latest is chronological; Top is X's relevance ranking.",
                )

            st.text_input(
                "Apify API token",
                type="password",
                key=session.APIFY_TOKEN,
                placeholder="apify_api_...",
                help=(
                    "Create a token in Apify Console → Settings → Integrations. "
                    "It stays in this browser session and is never logged."
                ),
            )
            st.caption(
                "Apify bills per scraped result. Get a token at "
                "[console.apify.com/settings/integrations](https://console.apify.com/settings/integrations)."
            )
            submitted = st.form_submit_button(
                "Analyze comments",
                type="primary",
                icon=":material/rocket_launch:",
                width="stretch",
            )

        if submitted:
            request = AnalysisRequest(
                platform=st.session_state[session.PLATFORM],
                inputs=parse_inputs(st.session_state.get(session.INPUTS, "")),
                limit=int(st.session_state.get(session.COMMENTS_LIMIT, spec.min_results)),
                include_replies=bool(st.session_state.get(session.INCLUDE_REPLIES, False)),
                x_query_type=str(st.session_state.get(session.X_QUERY_TYPE, "Latest")),
            )
            if not request.inputs:
                st.error(
                    f"Enter at least one {spec.input_label.lower().rstrip('s')} before running."
                )
            else:
                _run_live(request)


def _filtered_frame(run: AnalysisRun) -> pd.DataFrame:
    return filter_comments(
        run.df,
        sentiment=str(st.session_state.get(f"sentiment_filter_{run.id}", "All")),
        query=str(st.session_state.get(f"search_{run.id}", "")),
        min_confidence=float(st.session_state.get(f"confidence_{run.id}", 0.0)),
    )


def _render_comments(run: AnalysisRun) -> None:
    filter_col, search_col, confidence_col = st.columns([1.3, 2, 1.2])
    filter_col.segmented_control(
        "Sentiment",
        options=["All", *SENTIMENTS],
        format_func=lambda value: "All" if value == "All" else SENTIMENT_LABELS[value],
        default="All",
        key=f"sentiment_filter_{run.id}",
        required=True,
    )
    search_col.text_input(
        "Search comments",
        key=f"search_{run.id}",
        placeholder="Search text or author",
    )
    confidence_col.slider(
        "Minimum confidence",
        min_value=0.0,
        max_value=1.0,
        value=0.0,
        step=0.05,
        format="%.2f",
        key=f"confidence_{run.id}",
    )

    filtered = _filtered_frame(run)
    display = filtered[
        ["text", "sentiment", "confidence", "author", "created_at", "likes", "url"]
    ].copy()
    display["sentiment"] = display["sentiment"].str.title()
    display["created_at"] = display["created_at"].map(ui.format_timestamp)
    st.dataframe(
        display,
        hide_index=True,
        width="stretch",
        column_config={
            "text": st.column_config.TextColumn("Comment", width="large"),
            "sentiment": st.column_config.TextColumn("Sentiment", width="small"),
            "confidence": st.column_config.NumberColumn("Confidence", format="%.2f"),
            "author": st.column_config.TextColumn("Author", width="medium"),
            "created_at": st.column_config.TextColumn("Posted"),
            "likes": st.column_config.NumberColumn("Likes", format="%d"),
            "url": st.column_config.LinkColumn("Link", display_text="Open"),
        },
    )
    st.caption(f"Showing {len(display):,} of {run.count:,} comments.")


def _render_downloads(run: AnalysisRun) -> None:
    st.markdown("#### Export")
    excel_col, csv_col, json_col = st.columns(3)
    excel_col.download_button(
        "Excel workbook",
        data=exports.to_excel_bytes(run.df, run.summary),
        file_name=exports.export_filename(run, "xlsx"),
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        icon=":material/table_view:",
        width="stretch",
        key=f"excel_{run.id}",
    )
    csv_col.download_button(
        "CSV",
        data=exports.to_csv_bytes(run.df),
        file_name=exports.export_filename(run, "csv"),
        mime="text/csv",
        icon=":material/download:",
        width="stretch",
        key=f"csv_{run.id}",
    )
    json_col.download_button(
        "Raw JSON",
        data=exports.to_json_bytes(run.raw_items),
        file_name=exports.export_filename(run, "json"),
        mime="application/json",
        icon=":material/data_object:",
        width="stretch",
        key=f"json_{run.id}",
    )


def _render_dashboard(run: AnalysisRun) -> None:
    st.subheader(run.title)
    ui.render_run_badges(run)
    ui.render_metric_cards(run.summary)
    st.markdown(ui.dominant_sentence(run.summary))

    overview, comments, clouds = st.tabs(["Overview", "Comments", "Word clouds"])
    with overview:
        st.altair_chart(visuals.sentiment_chart(run.summary), width="stretch")
        st.caption(
            f"Mean model confidence: **{run.summary.mean_confidence:.1%}**. "
            "Confidence is the model's score, not a guarantee of accuracy."
        )
        ui.render_warnings(run)
        _render_downloads(run)

    with comments:
        _render_comments(run)

    with clouds:
        columns = st.columns(3)
        for column, sentiment in zip(columns, SENTIMENTS):
            with column:
                st.markdown(f"#### {SENTIMENT_LABELS[sentiment]}")
                texts = visuals.wordcloud_texts(run.df, sentiment)
                image = visuals.wordcloud_bytes(texts, sentiment)
                if image is None:
                    st.info("No words were available for this sentiment.")
                else:
                    st.image(image, width="stretch")
                st.caption(f"{len(texts):,} comments")


def render() -> None:
    """Render the Analyze page."""
    session.init_session_state()
    if st.session_state.pop(session.PENDING_SAMPLE, False):
        _run_sample()
        # Success reruns the app; if the sample failed, keep the page usable.

    active = session.get_active_run()
    if active is None:
        _render_empty_state()
    _render_form(expanded=active is None)

    if active is not None:
        st.divider()
        _render_dashboard(active)

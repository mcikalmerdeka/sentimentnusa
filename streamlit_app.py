"""SentimentNusa — Streamlit composition root."""

from __future__ import annotations

import streamlit as st

from sentimentnusa import config, session

config.configure_logging()

st.set_page_config(
    page_title="SentimentNusa",
    page_icon=":material/insights:",
    layout="wide",
    initial_sidebar_state="expanded",
)

session.init_session_state()


@st.dialog("Reset session")
def confirm_reset() -> None:
    """Clear every in-memory analysis and the Apify token."""
    st.warning(
        "This clears every analysis, filter, and the Apify token for this browser session. "
        "Downloaded files are unaffected."
    )
    left, right = st.columns(2)
    if left.button("Reset everything", type="primary", width="stretch"):
        session.reset_session()
        st.rerun()
    if right.button("Cancel", width="stretch"):
        st.rerun()


def _render_sidebar() -> None:
    with st.sidebar:
        if config.LOGO_PATH.exists():
            st.image(str(config.LOGO_PATH), width=220)
        st.caption("Indonesian social sentiment")

        if st.button(
            "New analysis",
            type="primary",
            icon=":material/add_chart:",
            width="stretch",
            key="new_analysis",
        ):
            session.new_analysis()
            st.rerun()

        st.markdown("**Recent analyses**")
        runs = session.list_runs()
        if not runs:
            st.caption("No analyses yet. Try the sample on the Analyze page.")
        active = session.get_active_run()
        for run in runs:
            row = st.columns([5, 1], gap="small")
            if row[0].button(
                run.title,
                key=f"open_{run.id}",
                type="primary" if active and active.id == run.id else "secondary",
                width="stretch",
                help=f"{run.count} comments · {run.created_at[:16].replace('T', ' ')}",
            ):
                session.set_active_run(run.id)
                st.rerun()
            if row[1].button(
                "",
                key=f"delete_{run.id}",
                icon=":material/delete:",
                help="Delete this analysis",
            ):
                session.delete_run(run.id)
                st.rerun()

        st.caption("Runs are in-memory and reset on refresh.")
        if st.button(
            "Reset session",
            type="tertiary",
            icon=":material/restart_alt:",
            width="stretch",
            key="reset_session",
        ):
            confirm_reset()


_render_sidebar()

pages = [
    st.Page(
        "app_pages/analyze.py",
        title="Analyze",
        icon=":material/analytics:",
        default=True,
    ),
    st.Page(
        "app_pages/workflow.py",
        title="How it works",
        icon=":material/route:",
    ),
]
page = st.navigation(pages, position="top")
page.run()

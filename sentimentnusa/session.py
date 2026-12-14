"""Session-state keys and in-memory analysis history."""

from __future__ import annotations

from typing import Any, MutableMapping

import streamlit as st

from .config import DEFAULT_RESULTS, DEFAULT_X_QUERY_TYPE, MAX_RUNS_IN_SESSION
from .models import AnalysisRun

RUNS = "runs"
ACTIVE_RUN = "active_run_id"
APIFY_TOKEN = "apify_token"
INPUTS = "analysis_inputs"
PLATFORM = "platform"
COMMENTS_LIMIT = "comments_limit"
INCLUDE_REPLIES = "include_replies"
X_QUERY_TYPE = "x_query_type"
PENDING_SAMPLE = "pending_sample"

DEFAULT_STATE: dict[str, Any] = {
    ACTIVE_RUN: None,
    APIFY_TOKEN: "",
    INPUTS: "",
    PLATFORM: "tiktok",
    COMMENTS_LIMIT: DEFAULT_RESULTS,
    INCLUDE_REPLIES: False,
    X_QUERY_TYPE: DEFAULT_X_QUERY_TYPE,
    PENDING_SAMPLE: False,
}


def _newest_id(runs: dict[str, AnalysisRun]) -> str | None:
    if not runs:
        return None
    return max(runs.values(), key=lambda run: run.updated_at).id


def init_state(state: MutableMapping[str, Any]) -> None:
    """Apply defaults and repair a missing or invalid active run."""
    for key, value in DEFAULT_STATE.items():
        state.setdefault(key, value)
    runs = state.get(RUNS)
    if not isinstance(runs, dict):
        runs = {}
        state[RUNS] = runs
    active = state.get(ACTIVE_RUN)
    if active is not None and active not in runs:
        state[ACTIVE_RUN] = _newest_id(runs)


def init_session_state() -> None:
    init_state(st.session_state)


def list_runs_from_state(state: MutableMapping[str, Any]) -> list[AnalysisRun]:
    runs = state.get(RUNS) or {}
    return sorted(runs.values(), key=lambda run: run.updated_at, reverse=True)


def list_runs() -> list[AnalysisRun]:
    return list_runs_from_state(st.session_state)


def add_run_to_state(state: MutableMapping[str, Any], run: AnalysisRun) -> None:
    runs = state.setdefault(RUNS, {})
    runs[run.id] = run
    state[ACTIVE_RUN] = run.id
    while len(runs) > MAX_RUNS_IN_SESSION:
        oldest = min(runs.values(), key=lambda item: item.updated_at)
        runs.pop(oldest.id, None)


def add_run(run: AnalysisRun) -> None:
    add_run_to_state(st.session_state, run)


def get_active_run_from_state(state: MutableMapping[str, Any]) -> AnalysisRun | None:
    runs = state.get(RUNS) or {}
    active_id = state.get(ACTIVE_RUN)
    if active_id in runs:
        return runs[active_id]
    if active_id is None:
        return None
    repaired = _newest_id(runs)
    state[ACTIVE_RUN] = repaired
    return runs.get(repaired) if repaired else None


def get_active_run() -> AnalysisRun | None:
    return get_active_run_from_state(st.session_state)


def set_active_run(run_id: str | None) -> None:
    runs = st.session_state.get(RUNS) or {}
    st.session_state[ACTIVE_RUN] = run_id if run_id in runs else None


def delete_run_from_state(state: MutableMapping[str, Any], run_id: str) -> None:
    runs = state.get(RUNS) or {}
    runs.pop(run_id, None)
    active = state.get(ACTIVE_RUN)
    if active == run_id or (active is not None and active not in runs):
        state[ACTIVE_RUN] = _newest_id(runs)


def delete_run(run_id: str) -> None:
    delete_run_from_state(st.session_state, run_id)


def new_analysis() -> None:
    st.session_state[ACTIVE_RUN] = None


def clear_inputs() -> None:
    st.session_state[INPUTS] = ""


def reset_session() -> None:
    st.session_state.clear()
    init_session_state()

from sentimentnusa import session
from tests.fakes import make_run


def test_init_state_creates_defaults_and_repairs_active():
    state = {}
    session.init_state(state)
    assert state[session.ACTIVE_RUN] is None
    assert state[session.PLATFORM] == "tiktok"
    assert state[session.COMMENTS_LIMIT] == 10

    older = make_run("older", updated_at="2026-12-13T09:00:00+00:00")
    newer = make_run("newer", updated_at="2026-12-13T10:00:00+00:00")
    state[session.RUNS] = {older.id: older, newer.id: newer}
    state[session.ACTIVE_RUN] = "missing"
    session.init_state(state)
    assert state[session.ACTIVE_RUN] == "newer"


def test_add_list_delete_and_active_fallback():
    state = {}
    session.init_state(state)
    first = make_run("first", updated_at="2026-12-13T09:00:00+00:00")
    second = make_run("second", updated_at="2026-12-13T10:00:00+00:00")

    session.add_run_to_state(state, first)
    session.add_run_to_state(state, second)
    assert session.get_active_run_from_state(state).id == "second"
    assert [run.id for run in session.list_runs_from_state(state)] == ["second", "first"]

    session.delete_run_from_state(state, "second")
    assert session.get_active_run_from_state(state).id == "first"
    session.delete_run_from_state(state, "first")
    assert session.get_active_run_from_state(state) is None


def test_deleting_an_inactive_run_keeps_a_manual_empty_selection():
    state = {}
    session.init_state(state)
    first = make_run("first", updated_at="2026-12-13T09:00:00+00:00")
    second = make_run("second", updated_at="2026-12-13T10:00:00+00:00")
    session.add_run_to_state(state, first)
    session.add_run_to_state(state, second)
    state[session.ACTIVE_RUN] = None

    session.delete_run_from_state(state, "first")

    assert state[session.ACTIVE_RUN] is None


def test_run_cap_evicts_oldest():
    state = {}
    session.init_state(state)
    for index in range(21):
        run = make_run(f"run-{index}", updated_at=f"2026-12-13T{index:02d}:00:00+00:00")
        session.add_run_to_state(state, run)
    assert len(state[session.RUNS]) == 20
    assert "run-0" not in state[session.RUNS]
    assert state[session.ACTIVE_RUN] == "run-20"

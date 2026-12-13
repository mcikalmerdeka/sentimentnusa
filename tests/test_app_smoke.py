from pathlib import Path

from streamlit.testing.v1 import AppTest

from sentimentnusa import runtime
from tests.fakes import FakeAnalyzer

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "streamlit_app.py"
ANALYZE_APP = ROOT / "tests" / "pages" / "analyze_app.py"
WORKFLOW_APP = ROOT / "tests" / "pages" / "workflow_app.py"


def test_entrypoint_boots_to_the_empty_state():
    app = AppTest.from_file(APP, default_timeout=60).run()

    assert not app.exception
    assert any("Turn comments into a sentiment readout" in item.value for item in app.subheader)
    assert any(button.label == "Try sample data" for button in app.button)
    assert any(expander.label == "Run an analysis" for expander in app.expander)


def test_workflow_page_renders_the_pipeline_and_platform_table():
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.switch_page("app_pages/workflow.py").run()

    assert not app.exception
    assert any("The pipeline" in item.value for item in app.subheader)
    assert any("Platforms and inputs" in item.value for item in app.subheader)
    assert app.dataframe


def test_sample_run_renders_dashboard_and_history(monkeypatch):
    monkeypatch.setattr(runtime, "get_analyzer", lambda: FakeAnalyzer())
    app = AppTest.from_file(APP, default_timeout=60).run()
    next(button for button in app.button if button.label == "Try sample data").click().run()

    assert not app.exception
    assert any("Sample" in item.value for item in app.subheader)
    assert any(
        metric.label == "Comments analyzed" and metric.value == "25" for metric in app.metric
    )
    assert any("Sample" in button.label for button in app.button)
    assert [tab.label for tab in app.tabs] == ["Overview", "Comments", "Word clouds"]


def test_sidebar_new_analysis_then_restores_a_run(monkeypatch):
    monkeypatch.setattr(runtime, "get_analyzer", lambda: FakeAnalyzer())
    app = AppTest.from_file(APP, default_timeout=60).run()
    next(button for button in app.button if button.label == "Try sample data").click().run()

    next(button for button in app.button if button.label == "New analysis").click().run()
    assert any("Turn comments into a sentiment readout" in item.value for item in app.subheader)

    run_button = next(button for button in app.button if button.label.startswith("Sample"))
    run_button.click().run()
    assert any("Sample" in item.value for item in app.subheader)


def test_sidebar_delete_removes_the_active_run(monkeypatch):
    monkeypatch.setattr(runtime, "get_analyzer", lambda: FakeAnalyzer())
    app = AppTest.from_file(APP, default_timeout=60).run()
    next(button for button in app.button if button.label == "Try sample data").click().run()

    delete_button = next(button for button in app.button if button.label == "")
    delete_button.click().run()

    assert not app.exception
    assert not any("Sample" in item.value for item in app.subheader)
    assert any("Turn comments into a sentiment readout" in item.value for item in app.subheader)


def test_missing_token_shows_guidance_without_calling_apify():
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.text_area[0].set_value("https://www.tiktok.com/@u/video/1")
    next(button for button in app.button if button.label == "Analyze comments").click().run()

    assert not app.exception
    assert any("Enter your Apify API token" in item.value for item in app.error)


def test_analyze_page_wrapper_renders_without_the_entrypoint():
    app = AppTest.from_file(ANALYZE_APP, default_timeout=60).run()
    assert not app.exception
    assert any("Turn comments into a sentiment readout" in item.value for item in app.subheader)


def test_workflow_page_wrapper_renders_without_the_entrypoint():
    app = AppTest.from_file(WORKFLOW_APP, default_timeout=60).run()
    assert not app.exception
    assert any("How SentimentNusa works" in item.value for item in app.title)

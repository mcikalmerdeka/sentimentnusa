import json

import pandas as pd

from sentimentnusa.exports import (
    export_filename,
    to_csv_bytes,
    to_excel_bytes,
    to_json_bytes,
)
from tests.fakes import make_run


def test_csv_export_has_friendly_headers_and_content():
    run = make_run()
    data = to_csv_bytes(run.df).decode("utf-8-sig")
    assert "Comment" in data
    assert "Confidence" in data
    assert "comment 1" in data


def test_json_export_round_trips_raw_items():
    payload = to_json_bytes(({"text": "halo"}, {"text": "dunia"}))
    assert json.loads(payload) == [{"text": "halo"}, {"text": "dunia"}]


def test_excel_export_has_results_and_summary_sheets():
    run = make_run()
    data = to_excel_bytes(run.df, run.summary)
    results = pd.read_excel(pd.io.common.BytesIO(data), sheet_name="Results")
    summary = pd.read_excel(pd.io.common.BytesIO(data), sheet_name="Summary")
    assert "Comment" in results.columns
    assert "Sentiment" in summary.columns
    assert len(results) == 3


def test_export_filename_is_safe():
    run = make_run(platform="x", title="X · keyword")
    assert export_filename(run, "xlsx") == "sentimentnusa_x_2026-12-13.xlsx"

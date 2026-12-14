import io
import json

import pandas as pd
from openpyxl import load_workbook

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


def test_spreadsheet_exports_neutralize_formulas():
    run = make_run()
    run.df.loc[0, "text"] = '=HYPERLINK("https://evil.example","click")'
    run.df.loc[0, "author"] = "+cmd"

    csv_text = to_csv_bytes(run.df).decode("utf-8-sig")
    assert "'=HYPERLINK" in csv_text
    assert "'+cmd" in csv_text

    workbook = load_workbook(io.BytesIO(to_excel_bytes(run.df, run.summary)))
    sheet = workbook["Results"]
    assert sheet["A2"].value.startswith("'=HYPERLINK")
    assert sheet["A2"].data_type == "s"


def test_excel_export_handles_an_empty_frame():
    run = make_run(total=0)
    data = to_excel_bytes(run.df, run.summary)
    workbook = load_workbook(io.BytesIO(data))
    assert workbook["Results"].max_row == 1

"""In-memory export builders for Streamlit download buttons."""

from __future__ import annotations

import io
import json
from typing import Any, Iterable

import pandas as pd
from openpyxl.utils import get_column_letter

from .models import AnalysisRun, RunSummary

EXPORT_COLUMNS = {
    "text": "Comment",
    "clean_text": "Cleaned text",
    "sentiment": "Sentiment",
    "confidence": "Confidence",
    "platform": "Platform",
    "author": "Author",
    "created_at": "Posted at",
    "likes": "Likes",
    "url": "URL",
    "comment_id": "Comment ID",
}


_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _safe_text(value: Any) -> Any:
    """Neutralize spreadsheet formula injection while preserving the text."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return f"'{value}"
    return value


def export_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Return a stable, formula-safe frame for CSV and Excel exports."""
    available = [column for column in EXPORT_COLUMNS if column in df.columns]
    frame = df[available].rename(columns=EXPORT_COLUMNS).copy()
    for column in frame.columns:
        if pd.api.types.is_object_dtype(frame[column]) or pd.api.types.is_string_dtype(
            frame[column]
        ):
            frame[column] = frame[column].map(_safe_text)
    return frame


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    return export_frame(df).to_csv(index=False).encode("utf-8-sig")


def to_json_bytes(raw_items: Iterable[dict[str, Any]]) -> bytes:
    return json.dumps(list(raw_items), ensure_ascii=False, indent=2).encode("utf-8")


def _summary_tables(summary: RunSummary) -> tuple[pd.DataFrame, pd.DataFrame]:
    sentiment = pd.DataFrame(
        [
            {
                "Sentiment": label.title(),
                "Count": summary.count(label),
                "Share (%)": round(summary.percentage(label), 2),
            }
            for label in ("positive", "neutral", "negative")
        ]
    )
    metrics = pd.DataFrame(
        [
            {"Metric": "Total comments", "Value": summary.total},
            {"Metric": "Dominant sentiment", "Value": (summary.dominant or "—").title()},
            {"Metric": "Mean confidence", "Value": round(summary.mean_confidence, 4)},
        ]
    )
    return sentiment, metrics


def to_excel_bytes(df: pd.DataFrame, summary: RunSummary) -> bytes:
    """Write Results and Summary sheets into one in-memory workbook."""
    output = io.BytesIO()
    results = export_frame(df)
    sentiment, metrics = _summary_tables(summary)
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        results.to_excel(writer, sheet_name="Results", index=False)
        sentiment.to_excel(writer, sheet_name="Summary", index=False, startrow=0)
        metrics.to_excel(writer, sheet_name="Summary", index=False, startrow=len(sentiment) + 3)

        sheet = writer.sheets["Results"]
        for index, column in enumerate(results.columns, start=1):
            lengths = [len(str(column))]
            lengths.extend(len(str(value)) for value in results[column].head(50))
            width = max(lengths)
            sheet.column_dimensions[get_column_letter(index)].width = min(max(12, width + 2), 60)

        summary_sheet = writer.sheets["Summary"]
        summary_sheet.column_dimensions["A"].width = 24
        summary_sheet.column_dimensions["B"].width = 24
        summary_sheet.column_dimensions["C"].width = 14
    return output.getvalue()


def export_filename(run: AnalysisRun, extension: str) -> str:
    date = (run.created_at or "")[:10] or "undated"
    safe_platform = "".join(char for char in run.platform if char.isalnum() or char in "-_")
    return f"sentimentnusa_{safe_platform}_{date}.{extension}"

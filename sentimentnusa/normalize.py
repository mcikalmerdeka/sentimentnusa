"""Normalize heterogeneous Apify actor output into one curated DataFrame."""

from __future__ import annotations

import re
from typing import Any, Iterable

import pandas as pd

BASE_COLUMNS = ["text", "platform", "author", "created_at", "likes", "url", "comment_id"]

_FIELD_MAP: dict[str, dict[str, tuple[str, ...]]] = {
    "tiktok": {
        "text": ("text",),
        "author": ("uniqueId", "author"),
        "created_at": ("createTimeISO", "createTime"),
        "likes": ("diggCount", "likes"),
        "url": ("videoWebUrl", "submittedVideoUrl"),
        "comment_id": ("cid", "id"),
    },
    "instagram": {
        "text": ("text",),
        "author": ("ownerUsername", "owner.username"),
        "created_at": ("timestamp",),
        "likes": ("likesCount", "likes"),
        "url": ("commentUrl", "postUrl"),
        "comment_id": ("id",),
    },
    "facebook": {
        "text": ("text",),
        "author": ("profileName", "name"),
        "created_at": ("date", "timestamp"),
        "likes": ("likesCount", "likes"),
        "url": ("commentUrl", "facebookUrl", "inputUrl"),
        "comment_id": ("commentId", "id"),
    },
    "x": {
        "text": ("text", "display_text"),
        "author": ("author.userName", "author.name", "username", "userName"),
        "created_at": ("createdAt", "created_at", "date"),
        "likes": ("likeCount", "likes", "favorite_count"),
        "url": ("url", "twitterUrl"),
        "comment_id": ("id", "id_str"),
    },
}

_GENERIC_MAP = {
    "text": ("text", "display_text"),
    "author": ("author", "username", "userName", "ownerUsername"),
    "created_at": ("created_at", "createdAt", "timestamp", "date"),
    "likes": ("likes", "likeCount", "likesCount"),
    "url": ("url", "commentUrl", "postUrl"),
    "comment_id": ("id", "commentId"),
}


def _read(item: dict[str, Any], paths: Iterable[str]) -> Any:
    """Read the first non-empty value from a list of dotted paths."""
    for path in paths:
        value: Any = item
        for part in path.split("."):
            if not isinstance(value, dict):
                value = None
                break
            value = value.get(part)
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        return value
    return None


def _timestamp(value: Any) -> str:
    """Return an ISO-8601 UTC string or an empty string."""
    if value is None or value == "":
        return ""
    try:
        if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
            stamp = pd.to_datetime(int(value), unit="s", utc=True, errors="coerce")
        else:
            stamp = pd.to_datetime(value, utc=True, errors="coerce")
        if pd.isna(stamp):
            return ""
        return stamp.isoformat()
    except (TypeError, ValueError, OverflowError):
        return ""


def normalize_items(platform: str, items: Iterable[dict[str, Any]]) -> tuple[pd.DataFrame, tuple[str, ...]]:
    """Build a curated DataFrame and collect actor error items as warnings."""
    field_map = _FIELD_MAP.get(platform, _GENERIC_MAP)
    rows: list[dict[str, Any]] = []
    warnings: list[str] = []

    for item in items:
        if not isinstance(item, dict):
            continue
        error_code = item.get("errorCode")
        if error_code:
            message = str(item.get("error") or item.get("message") or "").strip()
            warning = str(error_code) if not message else f"{error_code}: {message}"
            if warning not in warnings:
                warnings.append(warning)
            continue

        text = _read(item, field_map["text"])
        if text is None:
            continue
        text = re.sub(r"\s+", " ", str(text)).strip()
        if not text:
            continue

        author = _read(item, field_map["author"])
        url = _read(item, field_map["url"])
        comment_id = _read(item, field_map["comment_id"])
        likes = _read(item, field_map["likes"])

        rows.append(
            {
                "text": text,
                "platform": platform,
                "author": str(author).strip() if author else "—",
                "created_at": _timestamp(_read(item, field_map["created_at"])),
                "likes": likes,
                "url": str(url).strip() if url else "",
                "comment_id": str(comment_id).strip() if comment_id else "",
            }
        )

    if not rows:
        return pd.DataFrame(columns=BASE_COLUMNS), tuple(warnings)

    df = pd.DataFrame(rows)
    df["likes"] = pd.to_numeric(df["likes"], errors="coerce").fillna(0).astype("int64")
    df = df[BASE_COLUMNS]
    return df, tuple(warnings)


def result_columns() -> list[str]:
    """Return the final column order used by the dashboard and exports."""
    return ["text", "clean_text", "sentiment", "confidence", "platform", "author", "created_at", "likes", "url", "comment_id"]

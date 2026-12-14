
from sentimentnusa.normalize import BASE_COLUMNS, normalize_items


def test_tiktok_mapping_and_numeric_coercion():
    df, warnings = normalize_items(
        "tiktok",
        [
            {
                "text": "  komentar  ",
                "uniqueId": "user1",
                "createTimeISO": "2026-12-13T10:00:00.000Z",
                "diggCount": "42",
                "videoWebUrl": "https://www.tiktok.com/@user1/video/1",
                "cid": "c1",
            }
        ],
    )
    assert warnings == ()
    row = df.iloc[0]
    assert row["text"] == "komentar"
    assert row["author"] == "user1"
    assert row["likes"] == 42
    assert row["created_at"].startswith("2026-12-13T10:00:00")
    assert row["url"].startswith("https://www.tiktok.com/")


def test_instagram_and_facebook_mapping():
    instagram, _ = normalize_items(
        "instagram",
        [{"text": "ig", "ownerUsername": "iguser", "timestamp": "2026-12-13T10:00:00Z", "likesCount": "7"}],
    )
    facebook, _ = normalize_items(
        "facebook",
        [{"text": "fb", "profileName": "FB User", "date": "2026-12-13T10:00:00Z", "likesCount": 3}],
    )
    assert instagram.iloc[0]["author"] == "iguser"
    assert instagram.iloc[0]["likes"] == 7
    assert facebook.iloc[0]["author"] == "FB User"
    assert facebook.iloc[0]["likes"] == 3


def test_x_mapping_supports_nested_author_and_display_text_fallback():
    df, _ = normalize_items(
        "x",
        [
            {
                "display_text": "tweet text",
                "author": {"userName": "xuser"},
                "createdAt": "Sat Dec 13 10:00:00 +0000 2026",
                "likeCount": 11,
                "url": "https://x.com/xuser/status/1",
                "id": "1",
            }
        ],
    )
    row = df.iloc[0]
    assert row["text"] == "tweet text"
    assert row["author"] == "xuser"
    assert row["likes"] == 11
    assert row["comment_id"] == "1"


def test_actor_error_items_become_warnings_and_are_not_rows():
    df, warnings = normalize_items(
        "tiktok",
        [
            {"errorCode": "POST_NOT_FOUND_OR_PRIVATE", "error": "Post is gone"},
            {"text": "usable", "cid": "c1"},
        ],
    )
    assert len(df) == 1
    assert warnings == ("POST_NOT_FOUND_OR_PRIVATE: Post is gone",)


def test_empty_items_return_stable_columns():
    df, warnings = normalize_items("facebook", [])
    assert df.empty
    assert list(df.columns) == BASE_COLUMNS
    assert warnings == ()

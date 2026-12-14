import pytest

from sentimentnusa.errors import ConfigurationError, ScraperError
from sentimentnusa.models import AnalysisRequest
from sentimentnusa.scraper import (
    ApifyScraper,
    build_actor_input,
    canonicalize_url,
    parse_inputs,
    validate_request,
)

TOKEN = "apify_api_" + "x" * 24


class FakeUser:
    def __init__(self, error: Exception | None = None):
        self.error = error

    def get(self):
        if self.error:
            raise self.error
        return {"id": "user"}


class FakeDataset:
    def __init__(self, items):
        self.items = items

    def iterate_items(self):
        return iter(self.items)


class FakeActor:
    def __init__(self, run):
        self.run = run

    def call(self, run_input):
        return self.run


class FakeClient:
    def __init__(self, run=None, items=None, token_error=None):
        self.run = run or {"status": "SUCCEEDED", "defaultDatasetId": "ds1"}
        self.items = items if items is not None else [{"text": "ok"}]
        self.token_error = token_error

    def user(self):
        return FakeUser(self.token_error)

    def actor(self, actor_id):
        return FakeActor(self.run)

    def dataset(self, dataset_id):
        return FakeDataset(self.items)


def test_parse_inputs_splits_newlines_and_commas_and_dedupes():
    assert parse_inputs("a\nb, a") == ("a", "b")


def test_canonicalize_url_strips_tracking_query():
    assert canonicalize_url("https://www.tiktok.com/@u/video/1?is_from_webapp=1") == (
        "https://www.tiktok.com/@u/video/1"
    )


def test_facebook_identity_query_is_preserved():
    assert canonicalize_url(
        "https://www.facebook.com/story.php?story_fbid=123&id=789&utm_source=x",
        "facebook",
    ) == "https://www.facebook.com/story.php?story_fbid=123&id=789"
    assert canonicalize_url(
        "https://www.facebook.com/watch/?v=123456&ref=share",
        "facebook",
    ) == "https://www.facebook.com/watch?v=123456"


def test_validate_request_rejects_wrong_domain_and_low_limits():
    wrong = AnalysisRequest(platform="tiktok", inputs=("https://example.com/video/1",), limit=10)
    with pytest.raises(ConfigurationError):
        validate_request(wrong)

    too_few = AnalysisRequest(platform="x", inputs=("prabowo",), limit=10)
    with pytest.raises(ConfigurationError):
        validate_request(too_few)


def test_validate_request_canonicalizes_and_dedupes():
    request = AnalysisRequest(
        platform="tiktok",
        inputs=("https://www.tiktok.com/@u/video/1?x=1", "https://www.tiktok.com/@u/video/1?x=1"),
        limit=10,
    )
    prepared = validate_request(request)
    assert prepared.inputs == ("https://www.tiktok.com/@u/video/1",)


def test_build_actor_inputs_for_all_platforms():
    base = dict(inputs=("https://www.tiktok.com/@u/video/1",), limit=5)
    tiktok = build_actor_input(AnalysisRequest(platform="tiktok", **base))
    assert tiktok["commentsPerPost"] == 5
    assert tiktok["maxRepliesPerComment"] == 0

    x = build_actor_input(
        AnalysisRequest(platform="x", inputs=("prabowo",), limit=20, x_query_type="Top")
    )
    assert x["maxItems"] == 20
    assert x["queryType"] == "Top"


def test_scrape_returns_items_after_preflight():
    client = FakeClient(items=[{"text": "ok"}, {"text": "second"}])
    scraper = ApifyScraper(TOKEN, client=client)
    request = AnalysisRequest(platform="tiktok", inputs=("https://www.tiktok.com/@u/video/1",), limit=5)
    assert scraper.scrape(request) == [{"text": "ok"}, {"text": "second"}]


def test_scrape_rejects_bad_token_before_paid_run():
    client = FakeClient(token_error=RuntimeError("401"))
    scraper = ApifyScraper(TOKEN, client=client)
    request = AnalysisRequest(platform="tiktok", inputs=("https://www.tiktok.com/@u/video/1",), limit=5)
    with pytest.raises(ConfigurationError):
        scraper.scrape(request)


def test_scrape_surfaces_actor_failure_and_empty_dataset():
    failed = ApifyScraper(TOKEN, client=FakeClient(run={"status": "FAILED", "statusMessage": "bad"}))
    request = AnalysisRequest(platform="tiktok", inputs=("https://www.tiktok.com/@u/video/1",), limit=5)
    with pytest.raises(ScraperError):
        failed.scrape(request)

    empty = ApifyScraper(TOKEN, client=FakeClient(items=[]))
    with pytest.raises(ScraperError):
        empty.scrape(request)

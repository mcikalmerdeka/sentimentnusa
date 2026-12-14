"""Apify scraping with explicit validation and failures."""

from __future__ import annotations

import logging
import re
from dataclasses import replace
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from apify_client import ApifyClient

from .config import (
    MAX_INPUTS_PER_RUN,
    MAX_QUERY_LENGTH,
    MAX_RESULTS,
    X_LANGUAGE,
    get_actor_id,
    get_platform,
    get_secret,
)
from .errors import ConfigurationError, ScraperError
from .models import AnalysisRequest

logger = logging.getLogger(__name__)


def parse_inputs(raw: str) -> tuple[str, ...]:
    """Split a text area into inputs on newlines or commas."""
    parts = [part.strip() for part in re.split(r"[\n,]+", raw or "") if part.strip()]
    return tuple(dict.fromkeys(parts))


_FACEBOOK_ID_PARAMS = {"story_fbid", "id", "v", "fbid", "set"}


def canonicalize_url(value: str, platform: str | None = None) -> str:
    """Strip tracking parameters while preserving Facebook post identity."""
    value = value.strip()
    if not value:
        return ""
    if "://" not in value:
        value = f"https://{value}"
    parsed = urlparse(value)
    path = parsed.path.rstrip("/") or "/"

    query = ""
    if platform == "facebook":
        identity = [
            (key, item)
            for key, item in parse_qsl(parsed.query, keep_blank_values=True)
            if key in _FACEBOOK_ID_PARAMS
        ]
        query = urlencode(identity)

    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", query, ""))


def _host_matches(host: str, domains: tuple[str, ...]) -> bool:
    host = host.lower().split(":")[0]
    return any(host == domain or host.endswith(f".{domain}") for domain in domains)


def validate_request(request: AnalysisRequest) -> AnalysisRequest:
    """Validate limits and canonicalize inputs before spending credits."""
    if request.is_sample:
        return request

    spec = get_platform(request.platform)
    if not request.inputs:
        raise ConfigurationError(
            f"Enter at least one {spec.input_label.lower().rstrip('s')} for {spec.label}."
        )
    if len(request.inputs) > MAX_INPUTS_PER_RUN:
        raise ConfigurationError(f"Use at most {MAX_INPUTS_PER_RUN} inputs per run.")
    if request.limit < spec.min_results:
        raise ConfigurationError(
            f"{spec.label} needs at least {spec.min_results} results per run."
        )
    if request.limit > MAX_RESULTS:
        raise ConfigurationError(f"Use at most {MAX_RESULTS} results per run.")

    inputs: list[str] = []
    for raw in request.inputs:
        value = str(raw).strip()
        if not value:
            continue
        if spec.input_kind == "urls":
            canonical = canonicalize_url(value, spec.key)
            host = urlparse(canonical).netloc
            if not host or not _host_matches(host, spec.domains):
                expected = " or ".join(spec.domains)
                raise ConfigurationError(
                    f"'{value}' is not a {spec.label} URL. Expected a link containing {expected}."
                )
            inputs.append(canonical)
        else:
            if len(value) > MAX_QUERY_LENGTH:
                raise ConfigurationError(
                    f"Search terms must be {MAX_QUERY_LENGTH} characters or fewer."
                )
            inputs.append(value)

    inputs = list(dict.fromkeys(inputs))
    if not inputs:
        raise ConfigurationError(f"Enter at least one input for {spec.label}.")
    return replace(request, inputs=tuple(inputs))


def build_actor_input(request: AnalysisRequest) -> dict[str, Any]:
    """Map an AnalysisRequest to the actor's documented input schema."""
    spec = get_platform(request.platform)
    if spec.key == "tiktok":
        return {
            "postURLs": list(request.inputs),
            "commentsPerPost": request.limit,
            "topLevelCommentsPerPost": request.limit,
            "maxRepliesPerComment": 1 if request.include_replies else 0,
        }
    if spec.key == "instagram":
        return {
            "directUrls": list(request.inputs),
            "resultsLimit": request.limit,
            "includeNestedComments": request.include_replies,
        }
    if spec.key == "facebook":
        return {
            "startUrls": [{"url": url} for url in request.inputs],
            "resultsLimit": request.limit,
            "includeNestedComments": request.include_replies,
            "viewOption": "RANKED_UNFILTERED",
        }
    if spec.key == "x":
        return {
            "searchTerms": list(request.inputs),
            "maxItems": request.limit,
            "queryType": request.x_query_type,
            "lang": X_LANGUAGE,
        }
    raise ConfigurationError(f"Unsupported platform: {spec.key}")


def _run_value(run: Any, key: str) -> Any:
    if isinstance(run, dict):
        return run.get(key)
    getter = getattr(run, "get", None)
    if callable(getter):
        try:
            return getter(key)
        except Exception:  # noqa: BLE001 - fall back to attributes
            return getattr(run, key, None)
    return getattr(run, key, None)


class ApifyScraper:
    """Thin Apify client wrapper with a free preflight token check."""

    def __init__(self, token: str | None = None, client: Any | None = None) -> None:
        self.token = (token or "").strip()
        if not self.token:
            raise ConfigurationError(
                "Enter your Apify API token. It stays in this browser session only."
            )
        self.client = client or ApifyClient(self.token)
        self._validated = False

    def validate_token(self) -> None:
        """Verify the token with a free account lookup before a paid run."""
        if self._validated:
            return
        if len(self.token) < 20:
            raise ConfigurationError("That Apify token looks too short. Paste the full token.")
        try:
            self.client.user().get()
        except Exception as exc:  # noqa: BLE001 - converted to a user-facing error
            logger.warning("Apify token preflight failed")
            raise ConfigurationError(
                "Apify rejected this token. Copy it again from Apify Console → Settings → Integrations."
            ) from exc
        self._validated = True

    def scrape(self, request: AnalysisRequest) -> list[dict[str, Any]]:
        """Run the platform actor and return its dataset items."""
        prepared = validate_request(request)
        self.validate_token()
        spec = get_platform(prepared.platform)
        actor_id = get_actor_id(spec)
        run_input = build_actor_input(prepared)

        logger.info(
            "Starting Apify actor %s for %s with %d inputs and limit %d",
            actor_id,
            spec.label,
            len(prepared.inputs),
            prepared.limit,
        )
        try:
            run = self.client.actor(actor_id).call(run_input=run_input)
        except Exception as exc:  # noqa: BLE001 - converted to a user-facing error
            logger.exception("Apify actor %s failed to start", actor_id)
            raise ScraperError(
                f"Apify could not run the {spec.label} scraper. "
                "Check the token, the URL, and the actor's status page."
            ) from exc

        status = _run_value(run, "status")
        if status and str(status).upper() != "SUCCEEDED":
            message = str(_run_value(run, "statusMessage") or "").strip()
            detail = f" ({message})" if message else ""
            raise ScraperError(f"The {spec.label} actor finished with status {status}{detail}.")

        dataset_id = _run_value(run, "defaultDatasetId")
        if not dataset_id:
            raise ScraperError(f"The {spec.label} actor did not return a dataset.")

        try:
            items = list(self.client.dataset(dataset_id).iterate_items())
        except Exception as exc:  # noqa: BLE001 - converted to a user-facing error
            logger.exception("Could not read dataset %s", dataset_id)
            raise ScraperError(
                f"The {spec.label} run finished, but its dataset could not be read."
            ) from exc

        if not items:
            raise ScraperError(
                f"The {spec.label} actor returned no items. "
                "The post may be private, deleted, or unavailable without login."
            )
        logger.info("Fetched %d raw items from %s", len(items), spec.label)
        return items


def default_token() -> str | None:
    """Return the local-development token only for scripts and tests."""
    return get_secret("APIFY_TOKEN")

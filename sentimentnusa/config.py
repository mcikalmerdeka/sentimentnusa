"""Application paths, environment setup, platform specs, and theme tokens."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


def _configure_environment() -> None:
    """Set Hugging Face and plotting environment before heavy imports."""
    models_dir = PROJECT_ROOT / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HOME", str(models_dir))
    os.environ.setdefault("HF_HUB_CACHE", str(models_dir / "hub"))
    os.environ.setdefault("TRANSFORMERS_CACHE", str(models_dir))
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("MPLBACKEND", "Agg")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


_configure_environment()

MODELS_DIR = PROJECT_ROOT / "models"
ASSETS_DIR = PROJECT_ROOT / "assets"
LOGO_PATH = ASSETS_DIR / "SentimentNusa.png"

SENTIMENT_MODEL = "w11wo/indonesian-roberta-base-sentiment-classifier"
MAX_TEXT_LENGTH = 256
BATCH_SIZE = 16

SENTIMENTS = ("positive", "neutral", "negative")
SENTIMENT_LABELS = {
    "positive": "Positive",
    "neutral": "Neutral",
    "negative": "Negative",
}
SENTIMENT_COLORS = {
    "positive": "#15803D",
    "neutral": "#64748B",
    "negative": "#B91C1C",
}

MAX_INPUTS_PER_RUN = 5
MIN_RESULTS = 5
MAX_RESULTS = 500
DEFAULT_RESULTS = 10
MAX_RUNS_IN_SESSION = 20
DEFAULT_X_QUERY_TYPE = "Latest"
X_QUERY_TYPES = ("Latest", "Top")
X_LANGUAGE = "in"
DEFAULT_X_RESULTS = 20
MAX_QUERY_LENGTH = 200

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


@dataclass(frozen=True)
class PlatformSpec:
    """Everything the UI and scraper need to know about one platform."""

    key: str
    label: str
    input_kind: str
    actor_env: str
    default_actor: str
    min_results: int
    supports_replies: bool
    placeholder: str
    input_label: str
    domains: tuple[str, ...] = ()
    cost_note: str = "Apify bills per scraped result."


PLATFORMS: dict[str, PlatformSpec] = {
    "tiktok": PlatformSpec(
        key="tiktok",
        label="TikTok",
        input_kind="urls",
        actor_env="APIFY_TIKTOK_ACTOR",
        default_actor="BDec00yAmCm1QbMEI",
        min_results=MIN_RESULTS,
        supports_replies=True,
        placeholder="https://www.tiktok.com/@user/video/1234567890",
        input_label="TikTok video URLs",
        domains=("tiktok.com",),
        cost_note="TikTok comments are billed per result by Apify.",
    ),
    "instagram": PlatformSpec(
        key="instagram",
        label="Instagram",
        input_kind="urls",
        actor_env="APIFY_INSTAGRAM_ACTOR",
        default_actor="SbK00X0JYCPblD2wp",
        min_results=MIN_RESULTS,
        supports_replies=True,
        placeholder="https://www.instagram.com/p/ABC123/",
        input_label="Instagram post URLs",
        domains=("instagram.com", "instagr.am"),
        cost_note="Instagram comments are billed per result by Apify.",
    ),
    "facebook": PlatformSpec(
        key="facebook",
        label="Facebook",
        input_kind="urls",
        actor_env="APIFY_FACEBOOK_ACTOR",
        default_actor="us5srxAYnsrkgUv2v",
        min_results=MIN_RESULTS,
        supports_replies=True,
        placeholder="https://www.facebook.com/page/posts/post-id",
        input_label="Facebook post URLs",
        domains=("facebook.com", "fb.com", "fb.watch"),
        cost_note="Facebook comments are billed per result by Apify.",
    ),
    "x": PlatformSpec(
        key="x",
        label="X",
        input_kind="keywords",
        actor_env="APIFY_X_ACTOR",
        default_actor="CJdippxWmn9uRfooo",
        min_results=DEFAULT_X_RESULTS,
        supports_replies=False,
        placeholder="prabowo, makan bergizi gratis",
        input_label="X search keywords",
        cost_note="X results are billed per tweet by Apify; the actor requires at least 20.",
    ),
}

PLATFORM_KEYS = tuple(PLATFORMS)
PLATFORM_LABELS = {key: spec.label for key, spec in PLATFORMS.items()}


def get_platform(key: str) -> PlatformSpec:
    """Return a platform spec or raise a user-facing error."""
    try:
        return PLATFORMS[key]
    except KeyError as exc:
        raise ValueError(f"Unsupported platform: {key}") from exc


def get_actor_id(spec: PlatformSpec) -> str:
    """Return the configured actor ID, falling back to the public default."""
    return os.getenv(spec.actor_env, "").strip() or spec.default_actor


def get_secret(name: str) -> str | None:
    """Read an optional secret from the environment, then Streamlit secrets."""
    value = os.getenv(name)
    if value:
        return value
    try:
        import streamlit as st

        if name in st.secrets:
            secret = st.secrets[name]
            return str(secret) if secret else None
    except Exception:  # noqa: BLE001 - secrets are optional outside Streamlit
        return None
    return None


def configure_logging() -> None:
    """Configure one root handler; safe across Streamlit reruns."""
    if logging.getLogger().handlers:
        return
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)


def is_debug() -> bool:
    """Return whether technical error details should be shown."""
    return os.getenv("SENTIMENTNUSA_DEBUG", "").strip() == "1"

"""Typed application errors shown to users with actionable messages."""


class SentimentNusaError(Exception):
    """Base class for expected SentimentNusa failures."""


class ConfigurationError(SentimentNusaError):
    """Missing or invalid user input or configuration."""


class ScraperError(SentimentNusaError):
    """Apify actor or dataset failure."""


class ModelLoadError(SentimentNusaError):
    """The sentiment model could not be loaded."""


class AnalysisError(SentimentNusaError):
    """Sentiment analysis failed or returned nothing usable."""

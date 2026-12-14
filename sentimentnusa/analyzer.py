"""Hugging Face Indonesian sentiment classifier wrapper."""

from __future__ import annotations

import logging
import os
from typing import Any, Callable, Sequence

from .config import BATCH_SIZE, MAX_TEXT_LENGTH, MODELS_DIR, SENTIMENT_MODEL, get_secret
from .errors import AnalysisError, ModelLoadError
from .models import SentimentPrediction

logger = logging.getLogger(__name__)

_LABEL_MAP = {
    "positive": "positive",
    "pos": "positive",
    "positif": "positive",
    "negative": "negative",
    "neg": "negative",
    "negatif": "negative",
    "neutral": "neutral",
    "netral": "neutral",
}


class SentimentAnalyzer:
    """Load the Indonesian RoBERTa model lazily and predict sentiment."""

    def __init__(
        self,
        model_name: str = SENTIMENT_MODEL,
        cache_dir: str = str(MODELS_DIR),
        classifier: Any | None = None,
        pipeline_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self._classifier = classifier
        self._pipeline_factory = pipeline_factory

    @property
    def classifier(self) -> Any:
        if self._classifier is None:
            self._load()
        return self._classifier

    def _load(self) -> None:
        try:
            hf_token = get_secret("HF_TOKEN")
            if hf_token:
                os.environ.setdefault("HF_TOKEN", hf_token)
            if self._pipeline_factory is None:
                from transformers import pipeline

                factory = pipeline
            else:
                factory = self._pipeline_factory

            logger.info("Loading sentiment model %s", self.model_name)
            self._classifier = factory(
                "sentiment-analysis",
                model=self.model_name,
                tokenizer=self.model_name,
                device=-1,
                cache_dir=self.cache_dir,
            )
            logger.info("Sentiment model loaded")
        except Exception as exc:  # noqa: BLE001 - converted to a typed error
            logger.exception("Could not load sentiment model %s", self.model_name)
            raise ModelLoadError(
                "Could not load the Indonesian sentiment model. "
                "Check your internet connection and try again on the first run."
            ) from exc

    def _normalize_label(self, raw_label: Any) -> str:
        label = str(raw_label or "").strip().lower()
        if label in _LABEL_MAP:
            return _LABEL_MAP[label]

        if label.startswith("label_"):
            try:
                index = int(label.split("_", 1)[1])
                config = getattr(getattr(self.classifier, "model", None), "config", None)
                id2label = getattr(config, "id2label", {}) or {}
                mapped = str(id2label.get(index, "")).strip().lower()
                if mapped in _LABEL_MAP:
                    return _LABEL_MAP[mapped]
            except (ValueError, TypeError, IndexError):
                logger.debug("Could not resolve label index for %r", raw_label)

        raise AnalysisError(f"The sentiment model returned an unknown label: {raw_label!r}.")

    def _prediction(self, item: Any) -> SentimentPrediction:
        if isinstance(item, list):
            if not item:
                raise AnalysisError("The sentiment model returned an empty prediction.")
            item = item[0]
        if not isinstance(item, dict):
            raise AnalysisError("The sentiment model returned an unexpected result.")
        label = self._normalize_label(item.get("label"))
        try:
            score = float(item.get("score", 0.0))
        except (TypeError, ValueError):
            score = 0.0
        return SentimentPrediction(label=label, score=max(0.0, min(1.0, score)))

    def analyze_texts(self, texts: Sequence[str]) -> list[SentimentPrediction]:
        """Predict sentiment for a sequence of cleaned comments."""
        prepared = [str(text).strip() for text in texts]
        if not prepared:
            return []

        non_empty = [text for text in prepared if text]
        raw_results: list[Any] = []
        if non_empty:
            classifier = self.classifier
            try:
                result = classifier(
                    non_empty,
                    batch_size=BATCH_SIZE,
                    truncation=True,
                    max_length=MAX_TEXT_LENGTH,
                )
                raw_results = list(result)
            except Exception as exc:  # noqa: BLE001 - converted to a typed error
                logger.exception("Sentiment inference failed for %d comments", len(non_empty))
                raise AnalysisError("Sentiment analysis failed. Try a smaller batch.") from exc

        predictions: list[SentimentPrediction] = []
        cursor = 0
        for text in prepared:
            if not text:
                predictions.append(SentimentPrediction(label="neutral", score=0.0))
                continue
            if cursor >= len(raw_results):
                raise AnalysisError("The sentiment model returned fewer predictions than comments.")
            predictions.append(self._prediction(raw_results[cursor]))
            cursor += 1
        return predictions

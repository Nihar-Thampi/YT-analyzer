from __future__ import annotations
import logging
from typing import Optional

logger = logging.getLogger(__name__)

_pipeline = None


def _get_pipeline():
    global _pipeline
    if _pipeline is None:
        from transformers import pipeline
        logger.info("Loading SieBERT sentiment model (first use)…")
        _pipeline = pipeline(
            "sentiment-analysis",
            model="siebert/sentiment-roberta-large-english",
            device=0,  # GPU 0; falls back to CPU if unavailable
            truncation=True,
            max_length=512,
        )
        logger.info("SieBERT loaded.")
    return _pipeline


def classify_comments(texts: list[str], batch_size: int = 32) -> list[dict]:
    if not texts:
        return []
    pipe = _get_pipeline()
    results = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        results.extend(pipe(batch, truncation=True, max_length=512))
    # Normalise labels to POSITIVE / NEGATIVE / NEUTRAL
    normalised = []
    for r in results:
        label = r["label"].upper()
        if "POS" in label:
            label = "POSITIVE"
        elif "NEG" in label:
            label = "NEGATIVE"
        else:
            label = "NEUTRAL"
        normalised.append({"label": label, "score": r["score"]})
    return normalised

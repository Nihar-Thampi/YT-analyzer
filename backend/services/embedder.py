from __future__ import annotations
import logging
import numpy as np

logger = logging.getLogger(__name__)

_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        logger.info("Loading sentence-transformer embedder (first use)…")
        _model = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("Embedder loaded.")
    return _model


def embed(texts: list[str]) -> np.ndarray:
    model = _get_model()
    return model.encode(texts, normalize_embeddings=True, show_progress_bar=False).astype("float32")

from __future__ import annotations
import logging

logger = logging.getLogger(__name__)

_pipeline = None
_MAX_INPUT_TOKENS = 1024


def _get_pipeline():
    global _pipeline
    if _pipeline is None:
        from transformers import pipeline
        logger.info("Loading PEGASUS summarisation model (first use)…")
        _pipeline = pipeline(
            "summarization",
            model="google/pegasus-xsum",
            device=0,
            truncation=True,
        )
        logger.info("PEGASUS loaded.")
    return _pipeline


def summarize(texts: list[str]) -> str:
    if not texts:
        return ""
    pipe = _get_pipeline()
    combined = " ".join(texts)
    # Rough word-based truncation — PEGASUS tokeniser is not loaded separately
    words = combined.split()
    if len(words) > 700:
        combined = " ".join(words[:700])
    result = pipe(combined, max_length=150, min_length=40, do_sample=False)
    return result[0]["summary_text"]


def generate_recommendations(summary: str, sarcasm_analysis: str) -> list[str]:
    if not summary:
        return []
    pipe = _get_pipeline()
    prompt = (
        f"Based on this viewer feedback summary: {summary}\n"
        f"Sarcasm insight: {sarcasm_analysis}\n"
        "List 3 specific, actionable recommendations for the content creator to improve their content:"
    )
    words = prompt.split()
    if len(words) > 600:
        prompt = " ".join(words[:600])
    result = pipe(prompt, max_length=200, min_length=60, do_sample=False)
    raw = result[0]["summary_text"]
    lines = [l.strip().lstrip("-•123456789. ") for l in raw.split(".") if len(l.strip()) > 20]
    return lines[:5] if lines else [raw]

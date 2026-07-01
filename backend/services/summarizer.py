from __future__ import annotations
import logging

logger = logging.getLogger(__name__)

_model = None
_tokenizer = None


def _get_model():
    global _model, _tokenizer
    if _model is None:
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        logger.info("Loading DistilBART summarisation model (first use)…")
        _tokenizer = AutoTokenizer.from_pretrained("sshleifer/distilbart-cnn-12-6")
        _model = AutoModelForSeq2SeqLM.from_pretrained("sshleifer/distilbart-cnn-12-6")
        _model.eval()
        logger.info("DistilBART loaded.")
    return _model, _tokenizer


def _generate(text: str, max_length: int = 400, min_length: int = 180) -> str:
    import torch
    model, tokenizer = _get_model()
    inputs = tokenizer(text, return_tensors="pt", max_length=1024, truncation=True)
    with torch.no_grad():
        ids = model.generate(
            **inputs,
            max_length=max_length,
            min_length=min_length,
            num_beams=4,
            early_stopping=True,
            no_repeat_ngram_size=3,
        )
    return tokenizer.decode(ids[0], skip_special_tokens=True)


def _generate_fast(text: str, max_length: int = 80) -> str:
    """Greedy decoding for intermediate compression passes — ~4x faster than beam search."""
    import torch
    model, tokenizer = _get_model()
    inputs = tokenizer(text, return_tensors="pt", max_length=1024, truncation=True)
    with torch.no_grad():
        ids = model.generate(**inputs, max_length=max_length, min_length=10, num_beams=1)
    return tokenizer.decode(ids[0], skip_special_tokens=True)


def summarize(texts: list[str]) -> str:
    if not texts:
        return ""
    combined = " ".join(texts)
    words = combined.split()
    if len(words) > 700:
        combined = " ".join(words[:700])
    return _generate(combined, max_length=400, min_length=180)


def summarize_long(text: str, chunk_words: int = 500) -> str:
    """Map-reduce summarization for long texts like transcripts.
    Each chunk is compressed with fast greedy decoding to preserve full meaning,
    then all chunk summaries get a final beam-search pass for a coherent output."""
    if not text:
        return ""
    words = text.split()
    if len(words) <= chunk_words:
        return _generate(text, max_length=220, min_length=80)

    chunks = [
        " ".join(words[i : i + chunk_words])
        for i in range(0, len(words), chunk_words)
    ]
    chunk_summaries = [_generate_fast(chunk) for chunk in chunks]

    combined = " ".join(chunk_summaries)
    combined_words = combined.split()
    if len(combined_words) > 700:
        combined = " ".join(combined_words[:700])
    return _generate(combined, max_length=400, min_length=180)


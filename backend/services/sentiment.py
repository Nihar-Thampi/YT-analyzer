from __future__ import annotations
import logging

import torch

logger = logging.getLogger(__name__)

_siebert_model = None
_siebert_tokenizer = None

_zsl_model = None
_zsl_tokenizer = None

_AMBIGUOUS_THRESHOLD = 0.70


def _get_siebert():
    global _siebert_model, _siebert_tokenizer
    if _siebert_model is None:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        logger.info("Loading SieBERT sentiment model (first use)…")
        _siebert_tokenizer = AutoTokenizer.from_pretrained("siebert/sentiment-roberta-large-english")
        _siebert_model = AutoModelForSequenceClassification.from_pretrained(
            "siebert/sentiment-roberta-large-english"
        )
        _siebert_model.eval()
        logger.info("SieBERT loaded.")
    return _siebert_model, _siebert_tokenizer


def _get_zsl():
    global _zsl_model, _zsl_tokenizer
    if _zsl_model is None:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        logger.info("Loading zero-shot classifier for contextual sentiment (first use)…")
        _zsl_tokenizer = AutoTokenizer.from_pretrained("facebook/bart-large-mnli")
        _zsl_model = AutoModelForSequenceClassification.from_pretrained("facebook/bart-large-mnli")
        _zsl_model.eval()
        logger.info("Zero-shot classifier loaded.")
    return _zsl_model, _zsl_tokenizer


def _siebert_batch(texts: list[str]) -> list[dict]:
    model, tokenizer = _get_siebert()
    inputs = tokenizer(
        texts, return_tensors="pt", truncation=True, max_length=512, padding=True
    )
    with torch.no_grad():
        logits = model(**inputs).logits
    probs = torch.softmax(logits, dim=-1)
    id2label = model.config.id2label
    results = []
    for i in range(len(texts)):
        pred_id = int(probs[i].argmax())
        results.append({"label": id2label[pred_id], "score": float(probs[i][pred_id])})
    return results


def _contextual_label(text: str, transcript_context: str) -> str | None:
    """Re-classify ambiguous comment via NLI entailment against transcript context."""
    try:
        model, tokenizer = _get_zsl()
        candidate_labels = ["positive sentiment", "negative sentiment", "neutral sentiment"]
        hypothesis_template = f"Given a video about: {transcript_context[:300]}, this comment expresses {{}}."
        scores = []
        for label in candidate_labels:
            hypothesis = hypothesis_template.format(label)
            inputs = tokenizer(
                text[:512], hypothesis, return_tensors="pt", truncation=True, max_length=512
            )
            with torch.no_grad():
                logits = model(**inputs).logits
            # bart-large-mnli labels: 0=contradiction, 1=neutral, 2=entailment
            entailment = torch.softmax(logits, dim=-1)[0][2].item()
            scores.append(entailment)
        top = candidate_labels[scores.index(max(scores))]
        if "positive" in top:
            return "POSITIVE"
        if "negative" in top:
            return "NEGATIVE"
        return "NEUTRAL"
    except Exception as e:
        logger.warning(f"Contextual re-score failed: {e}")
        return None


def classify_comments(
    texts: list[str],
    batch_size: int = 32,
    transcript_context: str = "",
) -> list[dict]:
    if not texts:
        return []

    raw_results = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        raw_results.extend(_siebert_batch(batch))

    normalised = []
    for text, r in zip(texts, raw_results):
        label = r["label"].upper()
        score = r["score"]
        if "POS" in label:
            label = "POSITIVE"
        elif "NEG" in label:
            label = "NEGATIVE"
        else:
            label = "NEUTRAL"

        if transcript_context and score < _AMBIGUOUS_THRESHOLD:
            contextual = _contextual_label(text, transcript_context)
            if contextual:
                label = contextual

        normalised.append({"label": label, "score": score})
    return normalised

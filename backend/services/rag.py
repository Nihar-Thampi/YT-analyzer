from __future__ import annotations
import logging
import os
import pickle
import threading
from pathlib import Path

import faiss
import numpy as np

from backend.config import FAISS_DIR
from backend.services import embedder

logger = logging.getLogger(__name__)

_mistral_model = None
_mistral_tokenizer = None
_mistral_lock = threading.Lock()

MAX_PROMPT_TOKENS = 3800
PROMPT_TOKEN_MARGIN = 16        # slack for special tokens added by the tokenizer
MAX_COMMENT_CHARS = 500         # cap on each retrieved comment shown to the model


def _get_mistral():
    global _mistral_model, _mistral_tokenizer
    with _mistral_lock:
        if _mistral_model is None:
            _load_mistral()
    return _mistral_model, _mistral_tokenizer


def _load_mistral():
    global _mistral_model, _mistral_tokenizer
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    logger.info("Loading Mistral 7B Instruct (first use — this may take several minutes)…")
    if torch.cuda.is_available():
        dtype, device_map = torch.float16, "auto"
    elif torch.backends.mps.is_available():
        dtype, device_map = torch.float16, {"": "mps"}
    else:
        dtype, device_map = torch.bfloat16, "cpu"

    _mistral_tokenizer = AutoTokenizer.from_pretrained("mistralai/Mistral-7B-Instruct-v0.2")
    _mistral_model = AutoModelForCausalLM.from_pretrained(
        "mistralai/Mistral-7B-Instruct-v0.2",
        torch_dtype=dtype,
        device_map=device_map,
    )
    _mistral_model.eval()
    logger.info("Mistral 7B loaded.")


def _mistral_generate(prompt: str, max_new_tokens: int = 300) -> str:
    import torch
    model, tokenizer = _get_mistral()
    # Callers keep prompts bounded (see fit_prompt); never truncate here, which would cut the instruction.
    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
    with torch.no_grad():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id,
        )
    new_tokens = output_ids[0][inputs["input_ids"].shape[1]:]
    return tokenizer.decode(new_tokens, skip_special_tokens=True).strip()


def fit_prompt(tokenizer, head: str, context: str, tail: str, max_tokens: int = MAX_PROMPT_TOKENS) -> str:
    """Assemble head + context + tail within max_tokens by truncating only the context.

    `head` and `tail` (the instruction, the question and the closing [/INST]) always survive.
    """
    fixed = len(tokenizer.encode(head + tail, add_special_tokens=False)) + PROMPT_TOKEN_MARGIN
    budget = max(0, max_tokens - fixed)
    ids = tokenizer.encode(context, add_special_tokens=False)
    if len(ids) > budget:
        context = tokenizer.decode(ids[:budget], skip_special_tokens=True)
    return head + context + tail


def _index_path(video_id: int) -> Path:
    return FAISS_DIR / f"{video_id}.index"


def _texts_path(video_id: int) -> Path:
    return FAISS_DIR / f"{video_id}_texts.pkl"


# video_id -> (index mtime_ns, texts mtime_ns, faiss index, texts)
_index_cache: dict[int, tuple[int, int, object, list[str]]] = {}
_cache_lock = threading.Lock()


def _invalidate(video_id: int) -> None:
    with _cache_lock:
        _index_cache.pop(video_id, None)


def build_index(video_id: int, texts: list[str]) -> str:
    if not texts:
        return ""

    vectors = embedder.embed(texts)
    dim = vectors.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(vectors)

    idx_path = _index_path(video_id)
    txt_path = _texts_path(video_id)
    tmp_idx = idx_path.with_name(idx_path.name + ".tmp")
    tmp_txt = txt_path.with_name(txt_path.name + ".tmp")

    # Write to temp files then swap in, so a crash never leaves a half-written or mismatched pair
    faiss.write_index(index, str(tmp_idx))
    with open(tmp_txt, "wb") as f:
        pickle.dump(texts, f)
    os.replace(tmp_idx, idx_path)
    os.replace(tmp_txt, txt_path)
    _invalidate(video_id)

    return str(idx_path)


def delete_index(video_id: int) -> None:
    """Remove a video's index so it can no longer be served."""
    _invalidate(video_id)
    for path in (_index_path(video_id), _texts_path(video_id)):
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def _load_index(video_id: int):
    """Return (index, texts) or None, re-reading from disk only when the files changed."""
    idx_path, txt_path = _index_path(video_id), _texts_path(video_id)
    try:
        idx_mtime, txt_mtime = idx_path.stat().st_mtime_ns, txt_path.stat().st_mtime_ns
    except FileNotFoundError:
        _invalidate(video_id)
        return None

    with _cache_lock:
        cached = _index_cache.get(video_id)
    if cached and cached[0] == idx_mtime and cached[1] == txt_mtime:
        return cached[2], cached[3]

    index = faiss.read_index(str(idx_path))
    with open(txt_path, "rb") as f:
        texts: list[str] = pickle.load(f)
    with _cache_lock:
        _index_cache[video_id] = (idx_mtime, txt_mtime, index, texts)
    return index, texts


def retrieve(index, texts: list[str], query_vec, k: int) -> list[str]:
    """Top-k comment texts. FAISS pads missing hits with -1, which must not index from the end."""
    _, indices = index.search(query_vec, k)
    return [texts[i] for i in indices[0] if 0 <= i < len(texts)]


def interpret_sentiment(
    pos_pct: float,
    neg_pct: float,
    neu_pct: float,
    transcript_summary: str,
    comment_summary: str,
) -> str:
    """
    Uses Mistral to produce a 2-3 sentence contextual reading of how viewers
    felt about the video, grounded in both the transcript and comment sentiment numbers.
    """
    if not transcript_summary and not comment_summary:
        return ""
    context_parts = []
    if transcript_summary:
        context_parts.append(f"Video transcript summary: {transcript_summary[:500]}")
    if comment_summary:
        context_parts.append(f"Viewer comment summary: {comment_summary[:400]}")
    context_parts.append(
        f"Viewer sentiment breakdown: {pos_pct}% positive, {neg_pct}% negative, {neu_pct}% neutral."
    )
    prompt = (
        "[INST] You are a YouTube audience analyst.\n"
        + "\n".join(context_parts)
        + "\n\nIn 8-10 sentences, interpret how viewers felt about this video given its content. "
        "Only reference reactions that are relevant to the video's actual topic. "
        "If viewer comments appear to discuss unrelated subjects, note that and focus on "
        "what the sentiment numbers indicate about the video itself. [/INST]"
    )
    try:
        return _mistral_generate(prompt, max_new_tokens=600)
    except Exception as e:
        logger.warning(f"Sentiment interpretation failed: {e}")
        return ""


def contextual_summarize(texts: list[str], transcript_summary: str) -> str:
    """
    Mistral-powered comment summary grounded in the video's actual content.
    Uses 25 stratified comments at 120 chars each (~750 tokens) to stay well
    within Mistral's context window. Explicitly instructs the model to discard
    comments that are not about the video's subject.
    Returns "" on failure so the caller falls back to plain DistilBART.
    """
    if not texts or not transcript_summary:
        return ""

    MAX_SAMPLE = 50
    step = max(1, len(texts) // MAX_SAMPLE)
    sample = texts[::step][:MAX_SAMPLE]
    comment_block = "\n".join(f"- {t[:150]}" for t in sample)
    topic = transcript_summary[:400]

    prompt = (
        f"[INST] The video is about: {topic}\n\n"
        f"Viewer comments:\n{comment_block}\n\n"
        "Write a detailed 8-10 sentence summary of what viewers think and feel about this video. "
        "Focus on commenter opinions, reactions, praise, criticism, questions, and recurring themes. "
        "Quote or paraphrase specific viewer perspectives where possible. "
        "IMPORTANT: only include reactions that are directly about this video's topic. "
        "If comments discuss people, events, or topics not present in this video, explicitly note "
        "that most comments appear off-topic and describe only the relevant ones. "
        "Do not treat off-topic comments as reactions to this video. [/INST]"
    )
    try:
        return _mistral_generate(prompt, max_new_tokens=700)
    except Exception as e:
        logger.warning(f"Contextual summarize failed: {e}")
        return ""


def generate_recommendations(comment_summary: str, transcript_summary: str = "") -> list[str]:
    """
    Uses Mistral to produce actionable content improvement suggestions for the creator,
    grounded in what viewers actually said and what the video covered.
    """
    if not comment_summary:
        return []

    context_parts = []
    if transcript_summary:
        context_parts.append(f"Video content: {transcript_summary[:400]}")
    context_parts.append(f"Viewer feedback: {comment_summary[:500]}")

    prompt = (
        "[INST] You are an expert YouTube content strategist.\n"
        + "\n".join(context_parts)
        + "\n\nBased on the viewer feedback above, give 5 specific, actionable recommendations "
        "for how the creator can improve their future videos. "
        "Focus on things like: content depth, pacing, presentation style, topics viewers want more of, "
        "engagement techniques, and anything the audience seems to be missing or requesting. "
        "Do NOT summarize the video. Do NOT repeat facts from the video. "
        "Each recommendation should start with an action verb and be a concrete suggestion. "
        "Format as a numbered list. [/INST]"
    )
    try:
        raw = _mistral_generate(prompt, max_new_tokens=500)
        lines = []
        for line in raw.splitlines():
            line = line.strip().lstrip("0123456789.-) ")
            if len(line) > 20:
                lines.append(line)
        return lines[:5] if lines else [raw]
    except Exception as e:
        logger.warning(f"Recommendations generation failed: {e}")
        return []


def query(
    video_id: int,
    question: str,
    transcript_summary: str = "",
    comment_summary: str = "",
    k: int = 8,
    history: list[tuple[str, str]] | None = None,
) -> str:
    loaded = _load_index(video_id)
    if loaded is None:
        return "I am unable to answer the question."
    index, texts = loaded

    # Keep only the last few turns so the prompt stays inside Mistral's context window
    history = (history or [])[-4:]

    # Follow-ups like "what about the negative ones?" need the previous question to retrieve well
    search_text = f"{history[-1][0]} {question}" if history else question
    q_vec = embedder.embed([search_text])
    relevant = [t[:MAX_COMMENT_CHARS] for t in retrieve(index, texts, q_vec, k)]

    context_sections = []
    if transcript_summary:
        context_sections.append(f"Video summary (for context only):\n{transcript_summary[:500]}")
    if comment_summary:
        context_sections.append(f"Overall viewer opinion summary:\n{comment_summary[:500]}")
    if relevant:
        comment_block = "\n".join(f"- {t}" for t in relevant)
        context_sections.append(f"Most relevant viewer comments:\n{comment_block}")

    if history:
        turns = "\n\n".join(f"User: {q}\nAssistant: {a[:400]}" for q, a in history)
        context_sections.append(
            f"Earlier conversation (use it to understand follow-up questions):\n{turns}"
        )

    context = "\n\n".join(context_sections)
    head = "[INST] You are an analyst summarising what YouTube viewers think about a video.\n\n"
    tail = (
        f"\n\nQuestion: {question}\n\n"
        f"Answer based primarily on what the commenters said. "
        f"Reference specific viewer opinions, quotes, or recurring themes from the comments. "
        f"Use the video summary only as background context, not as the main source of your answer. "
        f"If the comments do not contain enough information to answer the question, "
        f"respond with exactly: I am unable to answer the question. [/INST]"
    )

    try:
        _, tokenizer = _get_mistral()
        # Only the context is truncated, so the question and closing [/INST] always reach the model
        prompt = fit_prompt(tokenizer, head, context, tail)
        answer = _mistral_generate(prompt, max_new_tokens=350)
    except Exception as e:
        logger.warning(f"RAG query failed: {e}")
        answer = ""
    return answer or "I am unable to answer the question."

from __future__ import annotations
import logging
import pickle
from pathlib import Path

import faiss
import numpy as np

from backend.config import FAISS_DIR
from backend.services import embedder

logger = logging.getLogger(__name__)

_mistral = None


def _get_mistral():
    global _mistral
    if _mistral is None:
        from transformers import pipeline
        logger.info("Loading Mistral 7B Instruct (first use — this may take several minutes)…")
        _mistral = pipeline(
            "text-generation",
            model="mistralai/Mistral-7B-Instruct-v0.2",
            device_map="auto",
            torch_dtype="auto",
        )
        logger.info("Mistral 7B loaded.")
    return _mistral


def _index_path(video_id: int) -> Path:
    return FAISS_DIR / f"{video_id}.index"


def _texts_path(video_id: int) -> Path:
    return FAISS_DIR / f"{video_id}_texts.pkl"


def build_index(video_id: int, texts: list[str]) -> str:
    if not texts:
        return ""

    vectors = embedder.embed(texts)
    dim = vectors.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(vectors)

    idx_path = _index_path(video_id)
    txt_path = _texts_path(video_id)

    faiss.write_index(index, str(idx_path))
    with open(txt_path, "wb") as f:
        pickle.dump(texts, f)

    return str(idx_path)


def query(video_id: int, question: str, k: int = 5) -> str:
    idx_path = _index_path(video_id)
    txt_path = _texts_path(video_id)

    if not idx_path.exists() or not txt_path.exists():
        return "No index available for this video."

    index = faiss.read_index(str(idx_path))
    with open(txt_path, "rb") as f:
        texts: list[str] = pickle.load(f)

    q_vec = embedder.embed([question])
    _, indices = index.search(q_vec, k)
    relevant = [texts[i] for i in indices[0] if i < len(texts)]

    context = "\n".join(f"- {t}" for t in relevant)
    prompt = (
        f"[INST] You are a helpful assistant analysing YouTube comments.\n"
        f"Relevant viewer comments:\n{context}\n\n"
        f"Question: {question}\n"
        f"Answer concisely based on the comments above. [/INST]"
    )

    pipe = _get_mistral()
    output = pipe(prompt, max_new_tokens=300, do_sample=False)[0]["generated_text"]

    # Strip the prompt from the output
    if "[/INST]" in output:
        answer = output.split("[/INST]")[-1].strip()
    else:
        answer = output[len(prompt):].strip()

    return answer or "I couldn't find a relevant answer in the comments."

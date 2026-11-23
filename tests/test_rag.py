import faiss
import numpy as np

from backend.services import rag


class PaddedIndex:
    """Mimics FAISS returning -1 when fewer than k vectors exist."""

    def search(self, vec, k):
        return np.zeros((1, k)), np.array([[1, 0] + [-1] * (k - 2)])


def test_retrieve_ignores_missing_hits():
    texts = ["first", "second"]
    out = rag.retrieve(PaddedIndex(), texts, None, k=5)
    assert out == ["second", "first"]  # no texts[-1] duplicate from the -1 padding


def test_retrieve_with_real_faiss_fewer_than_k(fake_embed):
    texts = ["only one", "and two"]
    vecs = rag.embedder.embed(texts)
    index = faiss.IndexFlatIP(vecs.shape[1])
    index.add(vecs)
    out = rag.retrieve(index, texts, rag.embedder.embed(["only one"]), k=8)
    assert sorted(out) == sorted(texts)


def test_fit_prompt_truncates_context_but_keeps_question(fake_tokenizer):
    head = "[INST] You are an analyst. "
    context = " ".join(f"word{i}" for i in range(5000))
    tail = " Question: what do viewers think? [/INST]"
    prompt = rag.fit_prompt(fake_tokenizer, head, context, tail, max_tokens=200)
    assert prompt.startswith(head)
    assert prompt.endswith("Question: what do viewers think? [/INST]")
    assert len(prompt.split()) <= 200
    assert "word4999" not in prompt


def test_fit_prompt_short_context_unchanged(fake_tokenizer):
    assert rag.fit_prompt(fake_tokenizer, "H ", "ctx", " T", max_tokens=100) == "H ctx T"


def test_query_prompt_keeps_question_with_huge_context(monkeypatch, fake_embed, fake_tokenizer):
    rag.build_index(1, [f"comment number {i} " + "x " * 400 for i in range(10)])
    seen = {}
    monkeypatch.setattr(rag, "_get_mistral", lambda: (None, fake_tokenizer))
    monkeypatch.setattr(rag, "_mistral_generate", lambda prompt, max_new_tokens=300: seen.setdefault("p", prompt) and "ok")
    monkeypatch.setattr(rag, "MAX_PROMPT_TOKENS", 300)
    answer = rag.query(1, "Why is everyone angry?", transcript_summary="s " * 1000, comment_summary="c " * 1000)
    assert answer == "ok"
    assert "Question: Why is everyone angry?" in seen["p"]
    assert seen["p"].rstrip().endswith("[/INST]")


def test_retrieved_comments_are_capped(monkeypatch, fake_embed, fake_tokenizer):
    rag.build_index(2, ["y" * 5000])
    seen = {}
    monkeypatch.setattr(rag, "_get_mistral", lambda: (None, fake_tokenizer))
    monkeypatch.setattr(rag, "_mistral_generate", lambda prompt, max_new_tokens=300: seen.setdefault("p", prompt) and "ok")
    rag.query(2, "q")
    assert "y" * (rag.MAX_COMMENT_CHARS + 1) not in seen["p"]
    assert "y" * rag.MAX_COMMENT_CHARS in seen["p"]


def test_index_is_cached_until_files_change(monkeypatch, fake_embed):
    rag.build_index(3, ["a b", "c d"])
    calls = []
    real = faiss.read_index
    monkeypatch.setattr(rag.faiss, "read_index", lambda p: calls.append(p) or real(p))
    rag._invalidate(3)
    rag._load_index(3)
    rag._load_index(3)
    assert len(calls) == 1
    rag.build_index(3, ["a b", "c d", "e f"])  # rebuild invalidates the cache
    _, texts = rag._load_index(3)
    assert len(calls) == 2 and len(texts) == 3


def test_delete_index_stops_serving(fake_embed):
    rag.build_index(4, ["a", "b"])
    assert rag._load_index(4) is not None
    rag.delete_index(4)
    assert rag._load_index(4) is None
    assert rag.query(4, "q") == "I am unable to answer the question."

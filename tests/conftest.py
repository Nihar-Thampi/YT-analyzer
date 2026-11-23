import os
import tempfile

# Must be set before any backend module is imported: isolates the DB/FAISS dir and supplies a secret.
_TMP = tempfile.mkdtemp(prefix="yt-analyzer-tests-")
os.environ["YT_ANALYZER_DATA_DIR"] = _TMP
# faiss and torch each bundle an OpenMP runtime; single-threaded avoids the macOS crash when both load
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ["APP_SECRET_KEY"] = "test-secret-key-that-is-long-enough-123"

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend import ratelimit  # noqa: E402
from backend.database import Base, SessionLocal, engine  # noqa: E402
from backend.main import app  # noqa: E402
from backend.models import Video  # noqa: E402
from backend.services import analysis_pipeline  # noqa: E402


@pytest.fixture(autouse=True)
def clean_state():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    ratelimit.login_failures.clear()
    ratelimit.register_attempts.clear()
    analysis_pipeline._running.clear()
    analysis_pipeline._status.clear()
    yield


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def make_user(client):
    def _make(email: str, password: str = "pw-12345678") -> dict:
        r = client.post("/auth/register", json={"email": email, "password": password})
        assert r.status_code == 201, r.text
        r = client.post("/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}, "email": email}
    return _make


@pytest.fixture
def make_video():
    def _make(owner_email: str, yt_id: str = "abcdefghijk") -> int:
        from backend.models import User
        with SessionLocal() as db:
            user = db.query(User).filter(User.email == owner_email).one()
            v = Video(user_id=user.id, yt_video_id=yt_id, title="t")
            db.add(v)
            db.commit()
            return v.id
    return _make


class FakeTokenizer:
    """Whitespace tokenizer: one token per word."""

    def encode(self, text, add_special_tokens=False):
        return text.split()

    def decode(self, ids, skip_special_tokens=True):
        return " ".join(ids)


@pytest.fixture
def fake_tokenizer():
    return FakeTokenizer()


@pytest.fixture
def fake_embed(monkeypatch):
    """Deterministic tiny embeddings so FAISS is real but no model is loaded."""
    from backend.services import embedder

    def _embed(texts):
        out = []
        for t in texts:
            rng = np.random.default_rng(abs(hash(t)) % (2**32))
            v = rng.standard_normal(8).astype("float32")
            out.append(v / np.linalg.norm(v))
        return np.stack(out)

    monkeypatch.setattr(embedder, "embed", _embed)

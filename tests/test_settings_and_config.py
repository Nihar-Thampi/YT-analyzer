import pytest
from sqlalchemy import text

from backend import config, crypto
from backend.database import SessionLocal, engine, migrate
from backend.models import User, UserSettings

KEY = "AIzaSyExampleKey-wxyz"


def _raw_key(email):
    with engine.connect() as conn:
        return conn.execute(text(
            "SELECT s.yt_api_key FROM user_settings s JOIN users u ON u.id = s.user_id WHERE u.email = :e"
        ), {"e": email}).scalar()


def test_settings_masked_and_encrypted_round_trip(client, make_user):
    user = make_user("a@example.com")
    r = client.put("/settings", json={"yt_api_key": KEY}, headers=user["headers"])
    assert r.status_code == 200
    body = r.json()
    assert body["has_key"] is True
    assert body["yt_api_key_masked"].endswith("wxyz")
    assert KEY not in r.text and "yt_api_key" not in body

    assert KEY not in client.get("/settings", headers=user["headers"]).text

    raw = _raw_key("a@example.com")
    assert raw.startswith(crypto.PREFIX) and KEY not in raw

    with SessionLocal() as db:  # decrypts transparently through the ORM
        assert db.query(UserSettings).one().yt_api_key == KEY

    r = client.put("/settings", json={"yt_api_key": ""}, headers=user["headers"])
    assert r.json() == {"use_selenium": False, "has_key": False, "yt_api_key_masked": None}


def test_plaintext_keys_are_migrated(client, make_user):
    make_user("a@example.com")
    with engine.begin() as conn:
        conn.execute(text("UPDATE user_settings SET yt_api_key = :k"), {"k": KEY})
    assert _raw_key("a@example.com") == KEY
    migrate()
    raw = _raw_key("a@example.com")
    assert raw.startswith(crypto.PREFIX) and KEY not in raw
    with SessionLocal() as db:
        assert db.query(UserSettings).one().yt_api_key == KEY
    migrate()  # idempotent
    assert _raw_key("a@example.com") == raw


def test_legacy_plaintext_readable_before_migration(client, make_user):
    user = make_user("a@example.com")
    with engine.begin() as conn:
        conn.execute(text("UPDATE user_settings SET yt_api_key = :k"), {"k": KEY})
    body = client.get("/settings", headers=user["headers"]).json()
    assert body["has_key"] is True and body["yt_api_key_masked"].endswith("wxyz")


def test_settings_created_when_missing(client, make_user):
    user = make_user("a@example.com")
    with SessionLocal() as db:
        db.query(UserSettings).delete()
        db.commit()
    r = client.get("/settings", headers=user["headers"])
    assert r.status_code == 200 and r.json()["has_key"] is False
    with SessionLocal() as db:
        db.query(UserSettings).delete()
        db.commit()
    assert client.put("/settings", json={"use_selenium": True}, headers=user["headers"]).json()["use_selenium"] is True


@pytest.mark.parametrize("bad", ["", "   ", "change-me-in-config-ini", "your-random-secret-here", "Secret", "change-me-please-now"])
def test_bad_secret_keys_rejected(bad):
    with pytest.raises(config.ConfigError):
        config.validate_secret_key(bad)


def test_good_secret_accepted():
    assert config.validate_secret_key("x" * 40) == "x" * 40

import pytest


def test_endpoints_require_auth(client):
    assert client.get("/videos").status_code in (401, 403)
    assert client.get("/settings").status_code in (401, 403)


def test_user_cannot_access_other_users_video(client, make_user, make_video):
    alice = make_user("alice@example.com")
    bob = make_user("bob@example.com")
    vid = make_video("alice@example.com")

    assert client.get(f"/videos/{vid}", headers=alice["headers"]).status_code == 200
    assert [v["id"] for v in client.get("/videos", headers=alice["headers"]).json()] == [vid]
    assert client.get("/videos", headers=bob["headers"]).json() == []

    for method, path in [
        ("get", f"/videos/{vid}"),
        ("get", f"/analytics/{vid}"),
        ("get", f"/analytics/{vid}/status"),
        ("get", f"/analytics/{vid}/transcript"),
        ("post", f"/analytics/{vid}/refresh"),
        ("get", f"/chat/{vid}/sessions"),
        ("get", f"/chat/{vid}/sessions/1/messages"),
        ("delete", f"/chat/{vid}/sessions/1"),
    ]:
        r = getattr(client, method)(path, headers=bob["headers"])
        assert r.status_code == 404, (method, path, r.status_code)
    r = client.post(f"/chat/{vid}", json={"message": "hi"}, headers=bob["headers"])
    assert r.status_code == 404


def test_login_lockout_after_repeated_failures(client, make_user):
    make_user("carol@example.com", "right-password")
    for _ in range(5):
        assert client.post("/auth/login", json={"email": "carol@example.com", "password": "bad"}).status_code == 401
    r = client.post("/auth/login", json={"email": "carol@example.com", "password": "right-password"})
    assert r.status_code == 429


def test_successful_login_resets_failures(client, make_user):
    make_user("dan@example.com", "right-password")
    for _ in range(3):
        client.post("/auth/login", json={"email": "dan@example.com", "password": "bad"})
    assert client.post("/auth/login", json={"email": "dan@example.com", "password": "right-password"}).status_code == 200
    for _ in range(4):
        assert client.post("/auth/login", json={"email": "dan@example.com", "password": "bad"}).status_code == 401


def test_register_rate_limited(client):
    codes = [client.post("/auth/register", json={"email": f"u{i}@example.com", "password": "pw-12345678"}).status_code for i in range(11)]
    assert codes[:10] == [201] * 10 and codes[10] == 429

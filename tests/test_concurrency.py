from backend.services import analysis_pipeline as ap


def test_claim_blocks_duplicates_until_release():
    assert ap.claim(7) is True
    assert ap.claim(7) is False
    assert ap.claim(8) is True  # other videos unaffected
    ap.release(7)
    assert ap.claim(7) is True


def test_refresh_returns_409_when_already_running(client, make_user, make_video, monkeypatch):
    user = make_user("a@example.com")
    vid = make_video("a@example.com")
    monkeypatch.setattr("backend.routes.analytics.run_analysis", lambda v: None)
    assert client.post(f"/analytics/{vid}/refresh", headers=user["headers"]).status_code == 202
    assert client.post(f"/analytics/{vid}/refresh", headers=user["headers"]).status_code == 409
    ap.release(vid)
    assert client.post(f"/analytics/{vid}/refresh", headers=user["headers"]).status_code == 202


def test_add_video_returns_409_when_analysis_running(client, make_user, make_video, monkeypatch):
    user = make_user("a@example.com")
    client.put("/settings", json={"yt_api_key": "AIzaSomething1234"}, headers=user["headers"])
    vid = make_video("a@example.com", "abcdefghijk")
    ap.claim(vid)
    called = []
    monkeypatch.setattr("backend.routes.videos.youtube_api.fetch_video", lambda *a: called.append(1))
    r = client.post("/videos/add", json={"url": "abcdefghijk"}, headers=user["headers"])
    assert r.status_code == 409
    assert not called  # refused before fetching or replacing comments


def test_run_analysis_releases_claim_on_failure():
    ap.claim(999)  # video 999 does not exist -> early failure path
    ap.run_analysis(999)
    assert ap.get_status(999).startswith("failed")
    assert ap.is_running(999) is False


def test_add_video_maps_errors(client, make_user, monkeypatch):
    user = make_user("a@example.com")
    client.put("/settings", json={"yt_api_key": "AIzaSomething1234"}, headers=user["headers"])

    def not_found(*a):
        raise ValueError("No video found for ID: x")
    monkeypatch.setattr("backend.routes.videos.youtube_api.fetch_video", not_found)
    assert client.post("/videos/add", json={"url": "abcdefghijk"}, headers=user["headers"]).status_code == 404

    from googleapiclient.errors import HttpError

    class Resp:
        def __init__(self, status):
            self.status, self.reason = status, "x"

    def server_error(*a):
        raise HttpError(Resp(500), b"boom")
    monkeypatch.setattr("backend.routes.videos.youtube_api.fetch_video", server_error)
    assert client.post("/videos/add", json={"url": "abcdefghijk"}, headers=user["headers"]).status_code == 502


def test_add_video_selenium_failure_is_502(client, make_user, monkeypatch):
    user = make_user("a@example.com")
    client.put("/settings", json={"use_selenium": True}, headers=user["headers"])

    def boom(_):
        raise RuntimeError("chrome crashed")
    monkeypatch.setattr("backend.routes.videos.selenium_scraper.scrape", boom)
    assert client.post("/videos/add", json={"url": "abcdefghijk"}, headers=user["headers"]).status_code == 502

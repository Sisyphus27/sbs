"""Tests for local port resolution when default port is unavailable/reserved."""
import pytest

from webapp import app as webapp_app


def test_resolve_port_uses_preferred_when_available(monkeypatch):
    monkeypatch.setattr(webapp_app, "_try_bind", lambda host, port: port)
    assert webapp_app._resolve_port("127.0.0.1", 5000) == 5000


def test_resolve_port_falls_back_when_preferred_blocked(monkeypatch):
    def fake_bind(host, port):
        if port == 5000:
            return None
        return port

    monkeypatch.setattr(webapp_app, "_try_bind", fake_bind)
    assert webapp_app._resolve_port("127.0.0.1", 5000) == webapp_app.FALLBACK_PORTS[0]


def test_resolve_port_uses_ephemeral_port_when_fixed_candidates_blocked(monkeypatch):
    def fake_bind(host, port):
        return 54321 if port == 0 else None

    monkeypatch.setattr(webapp_app, "_try_bind", fake_bind)
    assert webapp_app._resolve_port("127.0.0.1", 5000) == 54321


def test_resolve_port_raises_when_all_candidates_fail(monkeypatch):
    monkeypatch.setattr(webapp_app, "_try_bind", lambda host, port: None)
    with pytest.raises(OSError, match="Unable to bind"):
        webapp_app._resolve_port("127.0.0.1", 5000)


def test_run_respects_sbs_port_env_and_opens_resolved_url(monkeypatch):
    monkeypatch.setenv("SBS_PORT", "5000")
    monkeypatch.setattr(webapp_app, "_resolve_port", lambda host, preferred: 5800)

    captured = {}

    class FakeApp:
        def run(self, host, port):
            captured["run"] = (host, port)

    class FakeTimer:
        def __init__(self, interval, fn):
            captured["timer"] = (interval, fn)

        def start(self):
            captured["started"] = True
            captured["timer"][1]()

    monkeypatch.setattr(webapp_app, "create_app", lambda: FakeApp())
    monkeypatch.setattr(webapp_app, "Timer", FakeTimer)
    monkeypatch.setattr(webapp_app.webbrowser, "open", lambda url: captured.setdefault("url", url))

    webapp_app.run(open_browser=True)

    assert captured["run"] == ("127.0.0.1", 5800)
    assert captured["url"] == "http://127.0.0.1:5800/"
    assert captured["started"] is True

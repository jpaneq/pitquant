"""Verify remote job isolation and SPA delivery from an installed container package."""

from __future__ import annotations

from fastapi.testclient import TestClient
from scripts import cloud_cycle

from pitquant.api.app import create_app


def test_container_frontend_location(factory, settings, monkeypatch, tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>container-frontend</html>")
    monkeypatch.setenv("PITQUANT_FRONTEND_DIST", str(tmp_path))
    with TestClient(create_app(factory, settings)) as client:
        assert "container-frontend" in client.get("/pilotos").text
        assert client.get("/forward-pilots").json()["auto_orders"] is False


def test_cloud_refresh_failure_still_reviews_without_fitting(
    factory, settings, monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cloud_cycle, "get_settings", lambda: settings)
    monkeypatch.setattr(cloud_cycle, "make_engine", lambda *_: None)
    monkeypatch.setattr(cloud_cycle, "make_session_factory", lambda *_: factory)
    monkeypatch.setattr(cloud_cycle, "ingest_universe", lambda *_: {"status": "OK"})

    class FailedProvider:
        def __init__(self, *_):
            pass

        def spot(self):
            raise OSError("synthetic network failure")

    calls = []

    def review(*args, **kwargs):
        assert not kwargs.get("train") and not kwargs.get("candidate")
        calls.append(True)
        return {"orders_opened": 0}

    monkeypatch.setattr(cloud_cycle, "PublicProvider", FailedProvider)
    monkeypatch.setattr(cloud_cycle, "run_cycle", review)
    monkeypatch.setattr(cloud_cycle, "evaluate_positions", lambda *_: {"closed": 0})
    monkeypatch.setattr(cloud_cycle, "evaluate_virtual", lambda *_: {})
    assert cloud_cycle.main() == 1
    assert calls == [True]
    assert (tmp_path / "data/reports/cloud-cycle-latest.json").exists()

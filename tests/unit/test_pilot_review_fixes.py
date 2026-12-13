"""Regressions found in the 2026-12-13 pilot review (display/reporting only)."""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from pitquant.db.models import Security, TickerHistory
from pitquant.db.session import create_all, make_engine, make_session_factory
from pitquant.forward import service


def _report_module():
    path = Path(__file__).resolve().parents[2] / "scripts" / "free_cloud_report.py"
    spec = importlib.util.spec_from_file_location("free_cloud_report_fix", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_operations_without_profile_use_open_ticker_not_uuid(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 't.db'}")
    create_all(engine)
    with make_session_factory(engine)() as s:
        a = Security(name="SYNREP FIXTURE", exchange="XMAD", currency="EUR", is_synthetic=True)
        b = Security(name="SYNAAA FIXTURE", exchange="XNYS", currency="USD", is_synthetic=True)
        c = Security(name="SYNNONE FIXTURE", exchange="XNYS", currency="USD", is_synthetic=True)
        s.add_all([a, b, c])
        s.flush()
        s.add_all(
            [
                TickerHistory(
                    security_id=a.security_id,
                    ticker="SYNOLD",
                    exchange="XMAD",
                    valid_from=date(2011, 1, 1),
                    valid_to=date(2015, 1, 1),
                ),
                TickerHistory(
                    security_id=a.security_id,
                    ticker="SYNREP",
                    exchange="XMAD",
                    valid_from=date(2015, 1, 1),
                ),
                TickerHistory(
                    security_id=b.security_id,
                    ticker="SYNHIST",
                    exchange="XNYS",
                    valid_from=date(2011, 1, 1),
                ),
            ]
        )
        s.flush()
        labels = _report_module().ticker_labels(s)
    assert labels[a.security_id] == "SYNREP"  # closed interval ignored
    assert labels[b.security_id] == "SYNHIST"
    assert c.security_id not in labels  # caller falls back to the id: never invented


def test_cycle_counts_only_new_forecasts(monkeypatch):
    model = SimpleNamespace(record_id="m1", payload={"baseline": True, "universe": ["SYN"]})
    existing = SimpleNamespace(
        record_id="p-old", payload={"ticker": "SYN", "p_up": 0.6, "feature_date": "2026-12-11"}
    )
    store: dict[str, list] = {"MODEL": [model], "PREDICTION": [existing]}

    def fake_records(s, kind, market=None):
        return list(store.get(kind, [])) if market == "EQUITY" else []

    monkeypatch.setattr(service, "MARKETS", {"EQUITY": {}})
    monkeypatch.setattr(service, "records", fake_records)
    monkeypatch.setattr(service, "load_frame", lambda *a, **k: pd.DataFrame())
    monkeypatch.setattr(service, "review", lambda *a, **k: [])
    monkeypatch.setattr(service, "append", lambda *a, **k: None)

    class Session:
        def scalar(self, q):
            return object()  # replay markers already present

        def commit(self):
            pass

    # Weekend: the predictor returns the existing record for the same feature date.
    monkeypatch.setattr(service, "predict", lambda *a, **k: existing)
    weekend = service.run_cycle(Session(), Path("unused"))
    assert weekend["new_forecasts"] == 0
    assert weekend["forecasts"][0]["new"] is False

    fresh = SimpleNamespace(
        record_id="p-new", payload={"ticker": "SYN", "p_up": 0.6, "feature_date": "2026-12-14"}
    )
    monkeypatch.setattr(service, "predict", lambda *a, **k: fresh)
    weekday = service.run_cycle(Session(), Path("unused"))
    assert weekday["new_forecasts"] == 1
    assert weekday["forecasts"][0]["new"] is True

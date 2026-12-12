"""Cloud persistence must restore original bytes and keep all private routes protected."""

import base64
import hashlib
import importlib.util
import json
import sqlite3
import threading
from http.server import HTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from scripts.free_cloud_state import pack, seed, verify

from pitquant.db.session import create_all, make_engine


def test_seed_cannot_read_reserved_outcomes_or_research_datasets(tmp_path, monkeypatch):
    source = tmp_path / "source.db"
    engine = make_engine("sqlite+pysqlite:///" + str(source))
    create_all(engine)
    engine.dispose()
    original_connect = sqlite3.connect
    with original_connect(source) as s:
        s.execute("CREATE TABLE alembic_version(version_num TEXT)")
        s.execute("INSERT INTO alembic_version VALUES ('synthetic')")
    before = source.read_bytes()
    reads = set()

    def connect(database, **kwargs):
        c = original_connect(database, **kwargs)
        if kwargs.get("uri"):

            def authorize(action, table, column, db, trigger):
                if action == sqlite3.SQLITE_READ:
                    reads.add(table)
                    if table in {
                        "holdout_evaluations",
                        "realized_outcomes",
                        "research_targets",
                        "research_feature_snapshots",
                        "btc_prediction_snapshots",
                    }:
                        return sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_OK

            c.set_authorizer(authorize)
        return c

    monkeypatch.setattr(sqlite3, "connect", connect)
    seed(source, tmp_path / "runtime.db")
    assert source.read_bytes() == before
    assert "forward_pilot_records" in reads
    assert "research_targets" not in reads


def test_state_roundtrip_and_tamper(tmp_path):
    root = tmp_path / "state"
    root.mkdir()
    (root / "database.db").write_bytes(b"immutable synthetic bytes")
    archive = tmp_path / "state.tar.gz"
    pack(root, archive)
    verify(archive, tmp_path / "restored")
    assert (tmp_path / "restored/database.db").read_bytes() == b"immutable synthetic bytes"
    with pytest.raises(ValueError, match="new"):
        verify(archive, tmp_path / "restored")
    bad = tmp_path / "bad.tar.gz"
    import io
    import tarfile

    with tarfile.open(bad, "w:gz") as f:
        body = b'{"files": {}}'
        info = tarfile.TarInfo("STATE_MANIFEST.json")
        info.size = len(body)
        f.addfile(info, io.BytesIO(body))
        info = tarfile.TarInfo("extra")
        info.size = 3
        f.addfile(info, io.BytesIO(b"bad"))
    with pytest.raises(ValueError, match="integrity"):
        verify(bad)


def test_dashboard_fails_closed_and_never_serves_raw_private_files(tmp_path, monkeypatch):
    path = Path(__file__).resolve().parents[2] / "deploy/free-cloud/api/index.py"
    spec = importlib.util.spec_from_file_location("mobile_dashboard", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = tmp_path
    (tmp_path / "private").mkdir()
    (tmp_path / "private/snapshot.json").write_text(json.dumps({"private": "SECRET"}))
    (tmp_path / "private/panel.html").write_text("panel")
    server = HTTPServer(("127.0.0.1", 0), module.handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    auth = "Basic " + base64.b64encode(b"jairo:synthetic-password").decode()
    try:
        monkeypatch.delenv("PITQUANT_DASHBOARD_PASSWORD_SHA256", raising=False)
        for path in ("/", "/api/snapshot", "/private/snapshot.json"):
            with pytest.raises(HTTPError) as err:
                urlopen(Request(base + path, headers={"Authorization": auth}))
            assert err.value.code == 401
        monkeypatch.setenv(
            "PITQUANT_DASHBOARD_PASSWORD_SHA256",
            hashlib.sha256(b"synthetic-password").hexdigest(),
        )
        with urlopen(Request(base + "/api/snapshot", headers={"Authorization": auth})) as r:
            assert json.load(r) == {"private": "SECRET"}
            assert "no-store" in r.headers["Cache-Control"]
        with pytest.raises(HTTPError) as err:
            urlopen(Request(base + "/private/snapshot.json", headers={"Authorization": auth}))
        assert err.value.code == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

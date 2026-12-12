"""Transfer verification uses synthetic bytes and never deletes the source."""

import hashlib
import json

import pytest
from scripts.cloud_transfer import files, verify


def test_transferred_bytes_and_mutation_detection(tmp_path):
    root = tmp_path / "data"
    root.mkdir()
    source = root / "example.bin"
    source.write_bytes(b"synthetic")
    manifest = {
        "files": {
            "data/example.bin": {"bytes": 9, "sha256": hashlib.sha256(b"synthetic").hexdigest()}
        }
    }
    (tmp_path / "TRANSFER_MANIFEST.json").write_text(json.dumps(manifest))
    assert verify(tmp_path) == 0
    source.write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="mismatch"):
        verify(tmp_path)
    assert source.exists()


def test_active_sqlite_journal_blocks_transfer(tmp_path):
    (tmp_path / "example.db-wal").write_bytes(b"not a real SQLite database")
    with pytest.raises(ValueError, match="Stop/checkpoint"):
        files(tmp_path)


def test_links_require_explicit_mapping(tmp_path):
    (tmp_path / "linked").symlink_to(tmp_path / "missing")
    with pytest.raises(ValueError, match="Symlink"):
        files(tmp_path)

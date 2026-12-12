"""Stream stopped local data directly to SSH; no second local database/archive copy.

Usage: python scripts/cloud_transfer.py stream | ssh HOST 'tar -xzf - -C /srv/pitquant'
Then ON SERVER: python3 cloud_transfer.py verify --root /srv/pitquant
Refuses open databases, symlinks and existing SQLite journals. Never deletes data.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

EXCLUDE = {"backup-upload-20261103", "full-backup-stage", "__pycache__"}


class HashedReader:
    def __init__(self, source: BinaryIO):
        self.source = source
        self.sha256 = hashlib.sha256()

    def read(self, n: int = -1) -> bytes:
        data = self.source.read(n)
        self.sha256.update(data)
        return data


def files(root: Path) -> list[Path]:
    result = []
    for folder, directories, names in os.walk(root, followlinks=False):
        directories[:] = sorted(
            d for d in directories if d not in EXCLUDE and not (Path(folder) / d).is_symlink()
        )
        for name in sorted(names):
            p = Path(folder) / name
            if p.is_symlink():
                raise ValueError("Symlink requires explicit migration mapping: " + str(p))
            if name.endswith(("-wal", "-shm", "-journal")):
                raise ValueError("Stop/checkpoint databases before transfer: " + str(p))
            if name.startswith(".env") or p.suffix in {".key", ".pem"}:
                raise ValueError("Credentials require separate private transfer")
            result.append(p)
    return result


def stream(root: Path) -> None:
    candidates = files(root)
    probe = subprocess.run(["lsof", "-nP", "-Fn"], capture_output=True, text=True)
    if probe.returncode not in (0, 1):
        raise ValueError("Cannot inspect open files")
    opened = {line[1:] for line in probe.stdout.splitlines() if line.startswith("n")}
    if any(str(p.resolve()) in opened for p in candidates if p.suffix == ".db"):
        raise ValueError("Stop the app, schedulers and all database users before transfer")
    manifest = {}
    with tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz", compresslevel=1) as archive:
        for p in candidates:
            before = p.stat()
            name = "data/" + p.relative_to(root).as_posix()
            info = archive.gettarinfo(str(p), arcname=name)
            if not info.isfile():
                raise ValueError("Regular files only")
            with p.open("rb") as source:
                reader = HashedReader(source)
                archive.addfile(info, reader)
            after = p.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError("Source changed during transfer; do not activate server")
            manifest[name] = {"bytes": info.size, "sha256": reader.sha256.hexdigest()}
        body = json.dumps(
            {"created_at": datetime.now(UTC).isoformat(), "files": manifest}, sort_keys=True
        ).encode()
        info = tarfile.TarInfo("TRANSFER_MANIFEST.json")
        info.size = len(body)
        info.mode = 0o600
        archive.addfile(info, io.BytesIO(body))


def verify(root: Path) -> int:
    manifest = json.loads((root / "TRANSFER_MANIFEST.json").read_text())
    for name, item in manifest["files"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or relative.parts[0] != "data":
            raise ValueError("Unsafe manifest path")
        p = root / relative
        h = hashlib.sha256()
        with p.open("rb") as f:
            for block in iter(lambda: f.read(4 * 1024**2), b""):
                h.update(block)
        if p.stat().st_size != item["bytes"] or h.hexdigest() != item["sha256"]:
            raise ValueError("Transfer mismatch: " + name)
    print(json.dumps({"status": "TRANSFER_VERIFIED", "files": len(manifest["files"])}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["stream", "verify"])
    parser.add_argument("--root", type=Path, default=Path("data"))
    args = parser.parse_args()
    if args.action == "stream":
        stream(args.root.resolve())
        return 0
    return verify(args.root.resolve())


if __name__ == "__main__":
    raise SystemExit(main())

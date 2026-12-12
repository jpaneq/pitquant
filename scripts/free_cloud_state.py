"""Bounded operational copy and verified portable snapshots; never a research dataset.

No reserved outcome table is read. Originals are opened read-only. Complete historical
evidence belongs in the separately verified full-project backup, not each scheduled job.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sqlite3
import tarfile
from datetime import UTC, datetime
from pathlib import Path

TABLES = (
    "alembic_version",
    "data_sources",
    "issuers",
    "securities",
    "raw_source_archive",
    "security_profiles",
    "ticker_history",
    "identifier_history",
    "prices",
    "corporate_action_events",
    "corporate_actions",
    "dividends",
    "benchmarks",
    "benchmark_levels",
    "btc_data",
    "forward_pilot_records",
    "paper_positions",
    "paper_position_events",
    "position_reviews",
    "daily_picks",
    "daily_evaluations",
    "daily_virtual_evaluations",
    "simulations",
    "simulation_outcomes",
    "simulation_observations",
    "simulation_events",
    "simulation_postmortems",
)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def seed(source: Path, destination: Path) -> None:
    if destination.exists():
        raise ValueError("Destination must be new; never overwrite a database")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(f"file:{source.resolve()}?mode=ro", uri=True) as src:
        src.execute("BEGIN")
        schema = src.execute(
            "SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL "
            "AND name NOT LIKE 'sqlite_%' ORDER BY type='table' DESC"
        ).fetchall()
        with sqlite3.connect(destination) as dst:
            for kind, _, sql in schema:
                if kind == "table":
                    dst.execute(sql)
            for table in TABLES:
                # Identifiers come exclusively from the hardcoded allowlist.
                where = ""
                if table == "prices":
                    where = " WHERE session_date >= '2025-01-01'"
                elif table == "btc_data":
                    where = (
                        " WHERE source='BINANCE_SPOT' AND metric='spot' "
                        "AND cohort='FORWARD_PAPER' AND exchange_timestamp >= '2025-01-01'"
                    )
                cursor = src.execute(f'SELECT * FROM "{table}"{where}')
                placeholders = ",".join("?" for _ in cursor.description)
                for rows in iter(lambda cursor=cursor: cursor.fetchmany(2000), []):
                    dst.executemany(f'INSERT INTO "{table}" VALUES ({placeholders})', rows)
            for kind, _, sql in schema:
                if kind != "table":
                    dst.execute(sql)
            if dst.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Operational copy has missing references")
            if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Operational copy integrity failed")
    print(json.dumps({"operational_bytes": destination.stat().st_size, "originals_deleted": False}))


def pack(root: Path, output: Path) -> None:
    root = root.resolve()
    if output.resolve().is_relative_to(root):
        raise ValueError("Archive must be outside its source tree")
    files = sorted(p for p in root.rglob("*") if p.is_file())
    manifest = {}
    for p in files:
        if p.is_symlink() or p.name.startswith(".env") or p.name.endswith(("-wal", "-shm")):
            raise ValueError("Unsafe operational file")
        manifest[str(p.relative_to(root))] = {"sha256": sha(p), "bytes": p.stat().st_size}
    body = json.dumps({"files": manifest, "created_at": datetime.now(UTC).isoformat()}).encode()
    with tarfile.open(output, "x:gz") as archive:
        for p in files:
            archive.add(p, arcname=str(p.relative_to(root)), recursive=False)
        info = tarfile.TarInfo("STATE_MANIFEST.json")
        info.size = len(body)
        archive.addfile(info, io.BytesIO(body))
    # Read the actual archive, not just its upload metadata, before publication.
    verify(output)


def verify(archive_path: Path, destination: Path | None = None) -> None:
    if destination and destination.exists():
        raise ValueError("Restore destination must be new")
    got = {}
    manifest = None
    with tarfile.open(archive_path, "r|gz") as archive:
        for m in archive:
            path = Path(m.name)
            if not m.isfile() or path.is_absolute() or ".." in path.parts or m.name in got:
                raise ValueError("Unsafe or duplicate archive member")
            f = archive.extractfile(m)
            assert f is not None
            if m.name == "STATE_MANIFEST.json":
                if manifest is not None:
                    raise ValueError("Duplicate manifest")
                manifest = json.load(f)
                continue
            h = hashlib.sha256()
            n = 0
            target = destination / path if destination else None
            if target:
                target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") if target else open("/dev/null", "wb") as out:
                for block in iter(lambda f=f: f.read(1024 * 1024), b""):
                    h.update(block)
                    n += len(block)
                    out.write(block)
            got[m.name] = {"sha256": h.hexdigest(), "bytes": n}
    if manifest is None or manifest["files"] != got:
        raise ValueError("State archive integrity mismatch")
    print(
        json.dumps(
            {"status": "STATE_RESTORE_VERIFIED", "files": len(got), "sha256": sha(archive_path)}
        )
    )


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["seed", "pack", "verify", "restore"])
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--destination", type=Path)
    args = p.parse_args()
    if args.action == "seed":
        assert args.destination
        seed(args.source, args.destination)
    elif args.action == "pack":
        assert args.destination
        pack(args.source, args.destination)
    else:
        verify(args.source, args.destination if args.action == "restore" else None)


if __name__ == "__main__":
    main()

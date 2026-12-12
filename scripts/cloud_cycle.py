"""Server-only scheduled refresh/review. No fit, no automatic entry, no past forward rebuild."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "2"

from pitquant.btc.providers import PublicProvider  # noqa: E402
from pitquant.config.settings import get_settings  # noqa: E402
from pitquant.core.timeutils import utc_now  # noqa: E402
from pitquant.data.archive import ArchiveStore  # noqa: E402
from pitquant.db.session import make_engine, make_session_factory  # noqa: E402
from pitquant.forward.service import run_cycle  # noqa: E402
from pitquant.positions.routine import evaluate_positions, evaluate_virtual  # noqa: E402
from pitquant.positions.universe_ingest import ingest_universe  # noqa: E402


def main() -> int:
    cfg = get_settings()
    factory = make_session_factory(make_engine(cfg.database.url))
    report: dict[str, Any] = {"started_at": utc_now().isoformat(), "errors": [], "orders_opened": 0}
    # Separate sessions ensure a provider failure does not roll back another source.
    for market in ("EQUITY", "BTC"):
        try:
            with factory() as s:
                store = ArchiveStore(Path(cfg.archive.root))
                report[market] = (
                    ingest_universe(s, cfg, store)
                    if market == "EQUITY"
                    else str(PublicProvider(s, store).spot())
                )
                if market == "EQUITY":
                    failed = [
                        t
                        for t, v in report[market].get("tickers", {}).items()
                        if v.startswith("FAILED:")
                    ]
                    if failed:
                        report["errors"].append({"market": market, "tickers": failed})
                s.commit()
        except Exception as exc:
            report["errors"].append({"market": market, "error": type(exc).__name__})
    with factory() as s:
        report["pilots"] = run_cycle(s, Path("data/forward-pilots-v1"), cfg=cfg)
        report["legacy"] = (
            {"status": "SKIPPED_PROVIDER_ERRORS"}
            if report["errors"]
            else {**evaluate_positions(s, cfg), **evaluate_virtual(s, cfg)}
        )
        s.commit()
    report["completed_at"] = utc_now().isoformat()
    destination = Path("data/reports/cloud-cycle-latest.json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, indent=2, default=str) + "\n")
    temporary.replace(destination)
    print(json.dumps(report, default=str))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

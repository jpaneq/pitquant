"""Server-only scheduled refresh/review. No fit, no automatic entry, no past forward rebuild."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "2"

from pitquant.btc.providers import PublicProvider  # noqa: E402
from pitquant.config.settings import get_settings  # noqa: E402
from pitquant.core.timeutils import utc_now  # noqa: E402
from pitquant.data.archive import ArchiveStore  # noqa: E402
from pitquant.db.models_positions import PaperPosition  # noqa: E402
from pitquant.db.models_routine import DailyPick  # noqa: E402
from pitquant.db.session import make_engine, make_session_factory  # noqa: E402
from pitquant.forward.engine import records  # noqa: E402
from pitquant.forward.service import run_cycle  # noqa: E402
from pitquant.positions.routine import evaluate_positions, evaluate_virtual  # noqa: E402
from pitquant.positions.universe_ingest import find_security, ingest_universe  # noqa: E402


def main() -> int:
    cfg = get_settings()
    factory = make_session_factory(make_engine(cfg.database.url))
    report: dict[str, Any] = {
        "started_at": utc_now().isoformat(),
        "errors": [],
        "warnings": [],
        "orders_opened": 0,
    }
    with factory() as s:
        required = set(s.scalars(select(PaperPosition.security_id)))
        required.update(
            s.scalars(select(DailyPick.security_id).where(DailyPick.status == "ANALYZED"))
        )
        required.discard(None)
        pilot_tickers = set()
        for model in records(s, "MODEL"):
            if model.market == "EQUITY":
                pilot_tickers.update(model.payload["universe"])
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
                    critical = [
                        t
                        for t in failed
                        if t.split(".")[0] in pilot_tickers
                        or find_security(s, t.split(".")[0]) in required
                    ]
                    if critical:
                        report["errors"].append({"market": market, "tickers": critical})
                    if extra := sorted(set(failed) - set(critical)):
                        report["warnings"].append(
                            {
                                "market": market,
                                "tickers": extra,
                                "reason": "PROVIDER_FAILED_OUTSIDE_EXISTING_PILOTS_AND_OPERATIONS",
                            }
                        )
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

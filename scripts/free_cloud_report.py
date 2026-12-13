"""Read only operational forecasts and paper trades for the protected mobile dashboard."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from pitquant.config.settings import get_settings
from pitquant.core.timeutils import utc_now
from pitquant.db.models import SecurityProfile, TickerHistory
from pitquant.db.models_positions import PaperPosition
from pitquant.db.models_routine import DailyEvaluation
from pitquant.db.session import make_engine, make_session_factory
from pitquant.forward.service import status


def ticker_labels(s: Session) -> dict[str, str]:
    """Display labels only: profile ticker, else the most recent open ticker interval.

    Securities without a descriptive profile (e.g. BME composition or routine-only
    securities) previously surfaced as raw UUIDs in the panel.
    """
    labels: dict[str, str] = {}
    for r in s.scalars(
        select(TickerHistory)
        .where(TickerHistory.valid_to.is_(None))
        .order_by(TickerHistory.valid_from, TickerHistory.id)
    ):
        labels[r.security_id] = r.ticker
    for p in s.scalars(select(SecurityProfile)):
        if p.current_ticker:
            labels[p.security_id] = p.current_ticker
    return labels


def main() -> None:
    cfg = get_settings()
    with make_session_factory(make_engine(cfg.database.url))() as s:
        report = status(s)
        tickers = ticker_labels(s)
        latest = {}
        for r in s.scalars(select(DailyEvaluation).order_by(DailyEvaluation.evaluated_at)):
            latest[r.position_id] = r
        report["operations"] = [
            {
                "id": p.position_id,
                "market": p.asset_type,
                "ticker": "BTC"
                if p.asset_type == "BTC"
                else tickers.get(p.security_id, p.security_id),
                "opened_at": p.opened_at.isoformat(),
                "horizon_months": p.horizon_months,
                "state": latest[p.position_id].state if p.position_id in latest else "PENDING",
                "return_pct": latest[p.position_id].return_pct if p.position_id in latest else None,
                "evaluated_at": latest[p.position_id].evaluated_at.isoformat()
                if p.position_id in latest
                else None,
            }
            for p in s.scalars(select(PaperPosition).order_by(PaperPosition.opened_at))
        ]
    report.update(
        generated_at=utc_now().isoformat(),
        scheduled="00:17 y 22:17 UTC; puede haber retrasos de GitHub",
        fits=0,
        holdout_outcomes_accessed=0,
        oot_outcomes_accessed=0,
    )
    usage = Path("data/reports/cloud-usage.json")
    report["usage"] = json.loads(usage.read_text()) if usage.exists() else None
    cycle = Path("data/reports/cloud-cycle-latest.json")
    report["cycle"] = json.loads(cycle.read_text()) if cycle.exists() else None
    target = Path("data/reports/mobile-dashboard.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, allow_nan=False, default=str) + "\n")
    print("Dashboard exported; no private payload printed")


if __name__ == "__main__":
    main()

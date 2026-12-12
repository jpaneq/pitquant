"""Usage must include retries and never invent an account quota."""

import json
from datetime import UTC, datetime

from scripts import cloud_usage as usage


def test_minutes_rounds_per_job_and_omits_pending_and_skipped():
    start = "2026-12-01T10:00:00Z"
    assert (
        usage.minutes(
            [
                {"started_at": start, "completed_at": "2026-12-01T10:00:01Z"},
                {"started_at": start, "completed_at": "2026-12-01T10:01:01Z"},
                {"started_at": start, "completed_at": None},
                {
                    "started_at": start,
                    "completed_at": "2026-12-01T10:01:01Z",
                    "conclusion": "skipped",
                },
            ]
        )
        == 3
    )


def test_retries_are_counted_and_remaining_unknown(monkeypatch):
    calls = []

    def fake(path):
        calls.append(path)
        if "jobs?" in path:
            return {
                "total_count": 1,
                "jobs": [
                    {"started_at": "2026-12-01T10:00:00Z", "completed_at": "2026-12-01T10:00:10Z"}
                ],
            }
        if "workflows/" in path:
            return {"total_count": 1}
        return {
            "total_count": 1,
            "workflow_runs": [{"id": 42, "status": "completed", "run_attempt": 2}],
        }

    monkeypatch.setattr(usage, "api", fake)
    report = usage.collect("owner/repo", datetime(2026, 12, 12, tzinfo=UTC))
    assert report["estimated_job_minutes"] == 2
    assert report["account_remaining"] is None
    assert any("/attempts/2/" in call for call in calls)
    assert all("2026-12-01" in call for call in calls if "created=" in call)


def test_failure_overwrites_stale_success(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")

    def fail(*args):
        raise ValueError("incomplete")

    monkeypatch.setattr(usage, "collect", fail)
    usage.main()
    report = json.loads((tmp_path / "data/reports/cloud-usage.json").read_text())
    assert report["status"] == "unavailable"
    assert "estimated_job_minutes" not in report

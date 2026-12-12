"""Repository-only Actions usage; never represents account billing balance."""

from __future__ import annotations

import json
import math
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path


def api(path: str) -> dict:
    return json.loads(subprocess.check_output(["gh", "api", path], timeout=30))


def minutes(jobs: list[dict]) -> int:
    total = 0
    for job in jobs:
        if job.get("started_at") and job.get("completed_at") and job.get("conclusion") != "skipped":
            seconds = (
                datetime.fromisoformat(job["completed_at"].replace("Z", "+00:00"))
                - datetime.fromisoformat(job["started_at"].replace("Z", "+00:00"))
            ).total_seconds()
            total += math.ceil(max(0, seconds) / 60)
    return total


def collect(repo: str, now: datetime) -> dict:
    month = now.strftime("%Y-%m-01")
    base = f"repos/{repo}/actions"
    runs = []
    for page in range(1, 11):
        data = api(f"{base}/runs?created=%3E%3D{month}&per_page=100&page={page}")
        runs.extend(data["workflow_runs"])
        if len(runs) >= data["total_count"]:
            break
    if len(runs) < data["total_count"]:
        raise ValueError("Run pagination limit reached")
    total = 0
    pending = 0
    for run in runs:
        pending += run["status"] != "completed"
        for attempt in range(1, run.get("run_attempt", 1) + 1):
            page = 1
            while True:
                jobs = api(
                    f"{base}/runs/{run['id']}/attempts/{attempt}/jobs?per_page=100&page={page}"
                )
                total += minutes(jobs["jobs"])
                if page * 100 >= jobs["total_count"]:
                    break
                page += 1
    pilots = api(f"{base}/workflows/pilots.yml/runs?created=%3E%3D{month}&per_page=1")[
        "total_count"
    ]
    return {
        "status": "available",
        "month": month[:7],
        "repository": repo,
        "estimated_job_minutes": total,
        "runs": len(runs),
        "pending_runs": pending,
        "pilot_runs": pilots,
        "pilot_run_limit": 70,
        "account_remaining": None,
    }


def main() -> None:
    now = datetime.now(UTC)
    try:
        report = collect(os.environ["GITHUB_REPOSITORY"], now)
    except (KeyError, ValueError, subprocess.SubprocessError):
        report = {"status": "unavailable", "account_remaining": None}
    report["observed_at"] = now.isoformat()
    target = Path("data/reports/cloud-usage.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report) + "\n")
    print("Usage report:", report["status"])


if __name__ == "__main__":
    main()

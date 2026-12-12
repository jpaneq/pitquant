"""Publish immutable private checkpoints, visible only after a downloaded restore verifies."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from free_cloud_state import pack, sha, verify

REPO = "jpaneq/pitquant-backups"


def gh(*args: str) -> str:
    return subprocess.check_output(["gh", *args], text=True)


def main() -> None:
    if not json.loads(gh("repo", "view", REPO, "--json", "isPrivate"))["isPrivate"]:
        raise ValueError("Private state repository required")
    run = os.environ.get("GITHUB_RUN_ID", "seed")
    tag = "pilot-state-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + run
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "state.tar.gz"
        pack(Path("runtime"), archive)
        checksum = Path(tmp) / "STATE_SHA256.txt"
        checksum.write_text(sha(archive) + "  state.tar.gz\n")
        gh(
            "release",
            "create",
            tag,
            "--repo",
            REPO,
            "--draft",
            "--title",
            tag,
            "--notes",
            "Private operational checkpoint. Zero fits; no automatic orders.",
        )
        gh("release", "upload", tag, str(archive), str(checksum), "--repo", REPO)
        downloaded = Path(tmp) / "downloaded"
        gh("release", "download", tag, "--repo", REPO, "--dir", str(downloaded))
        if sha(downloaded / "state.tar.gz") != sha(archive):
            raise ValueError("Remote checkpoint SHA-256 mismatch; draft retained")
        verify(downloaded / "state.tar.gz")
        receipt = Path(tmp) / "STATE_RESTORE_VERIFIED.json"
        receipt.write_text(
            json.dumps(
                {
                    "tag": tag,
                    "sha256": sha(archive),
                    "verified_at": datetime.now(UTC).isoformat(),
                    "status": "DOWNLOADED_AND_STREAM_RESTORE_VERIFIED",
                    "originals_deleted": False,
                }
            )
        )
        gh("release", "upload", tag, str(receipt), "--repo", REPO)
        gh("release", "edit", tag, "--repo", REPO, "--draft=false", "--latest=false")
        print("PRIVATE_STATE_PUBLISHED", tag)


if __name__ == "__main__":
    main()

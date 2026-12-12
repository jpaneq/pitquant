"""Run as root ON SERVER to create private HTTPS access; never print passwords."""

from __future__ import annotations

import argparse
import os
import re
import secrets
from pathlib import Path

import bcrypt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hostname")
    args = parser.parse_args()
    if os.geteuid() != 0:
        raise ValueError("Run as root on server")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]{0,250}[a-zA-Z0-9]", args.hostname):
        raise ValueError("Valid DNS hostname required")
    root = Path("/etc/pitquant")
    root.mkdir(mode=0o700, exist_ok=True)
    access = root / "web-access.txt"
    if access.exists():
        raise ValueError("Existing access retained; rotation must be explicit")
    password = secrets.token_urlsafe(24)
    digest = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    template = Path(__file__).with_name("Caddyfile.template").read_text()
    for path, value in [
        (access, f"URL=https://{args.hostname}\nUSER=jairo\nPASSWORD={password}\n"),
        (root / "Caddyfile", template.replace("@@PASSWORD_HASH@@", digest)),
        (root / "server.env", f"PITQUANT_HOST={args.hostname}\n"),
    ]:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w") as f:
            f.write(value)
    print("Access stored privately in /etc/pitquant/web-access.txt; no credential printed")


if __name__ == "__main__":
    main()

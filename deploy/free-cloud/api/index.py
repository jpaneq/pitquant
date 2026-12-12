"""Read-only private dashboard. No DB, paid API, order or training on Vercel."""

import base64
import hashlib
import hmac
import os
from http.server import BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            return self.respond(200, b'{"status":"ok"}', "application/json")
        expected = os.environ.get("PITQUANT_DASHBOARD_PASSWORD_SHA256", "")
        try:
            auth = self.headers.get("Authorization", "")
            scheme, token = auth.split(" ", 1)
            user, password = base64.b64decode(token, validate=True).decode().split(":", 1)
            valid = (
                scheme == "Basic" and user == "jairo" and len(expected) == 64
                and hmac.compare_digest(hashlib.sha256(password.encode()).hexdigest(), expected)
            )
        except (ValueError, UnicodeError):
            valid = False
        if not valid:
            return self.respond(401, b"Acceso privado PITQuant", "text/plain", authenticate=True)
        if path == "/api/snapshot":
            file, mime = ROOT / "private/snapshot.json", "application/json"
        elif path in ("/", "/pilotos", "/operaciones"):
            file, mime = ROOT / "private/panel.html", "text/html"
        else:
            return self.respond(404, b"Not found", "text/plain")
        if not file.exists():
            return self.respond(503, b"Snapshot not available", "text/plain")
        return self.respond(200, file.read_bytes(), mime)

    def respond(self, code, body, mime, authenticate=False):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "private, no-store, max-age=0")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        if authenticate:
            self.send_header("WWW-Authenticate", 'Basic realm="PITQuant", charset="UTF-8"')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass  # Never log Authorization headers or private snapshots.

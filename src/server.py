"""Lightweight zero-dependency HTTP server for Idea Radar digest + SQLite feedback API."""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src import db
from src.config import DEFAULT_DB_PATH, DEFAULT_SITE_DIR
from src.render import render_digest_html


def make_handler(db_path: Path, site_dir: Path):
    class IdeaRadarHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:  # never crash if stdout pipe closes
            try:
                sys.stdout.write(f"[idea-radar] {self.address_string()} - {fmt % args}\n")
                sys.stdout.flush()
            except OSError:
                pass

        def _send_json(self, obj, status: int = 200) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_html(self, html_text: str, status: int = 200) -> None:
            raw = html_text.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            if path in ("/", "/index.html"):
                conn = db.connect(db_path)
                try:
                    digest = db.load_run_digest(conn)
                finally:
                    conn.close()
                if digest is not None:
                    self._send_html(render_digest_html(digest))
                    return
                static_idx = site_dir / "index.html"
                if static_idx.is_file():
                    self._send_html(static_idx.read_text(encoding="utf-8"))
                    return
                self._send_html("<h1>AI Idea Radar — пока нет ни одного выпуска. Запустите run.py</h1>", 200)
                return

            if path == "/api/health":
                self._send_json({"ok": True})
                return

            if path == "/api/votes":
                conn = db.connect(db_path)
                try:
                    vmap = db.get_feedback_map(conn)
                finally:
                    conn.close()
                self._send_json({"ok": True, "votes": vmap})
                return

            if path == "/api/digest":
                qs = urllib.parse.parse_qs(parsed.query)
                run_id = (qs.get("run_id") or [None])[0]
                conn = db.connect(db_path)
                try:
                    digest = db.load_run_digest(conn, run_id=run_id)
                finally:
                    conn.close()
                if digest is None:
                    self._send_json({"error": "not_found"}, 404)
                    return
                self._send_json(digest)
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/api/vote":
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 16384:
                    self._send_json({"error": "bad_length"}, 400)
                    return
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                item_id = str(body.get("item_id") or "").strip()
                vote = int(body.get("vote", 0))
                note = str(body.get("note") or "")[:240]
                if not item_id or vote not in (-1, 0, 1):
                    self._send_json({"error": "invalid_payload"}, 400)
                    return
            except Exception:
                self._send_json({"error": "invalid_json"}, 400)
                return

            conn = db.connect(db_path)
            try:
                res = db.set_feedback(conn, item_id=item_id, vote=vote, note=note)
            finally:
                conn.close()
            self._send_json({"ok": True, **res})

    return IdeaRadarHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AI Idea Radar web digest + feedback server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--site-dir", type=Path, default=DEFAULT_SITE_DIR)
    args = parser.parse_args()

    args.site_dir.mkdir(parents=True, exist_ok=True)
    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer((args.host, args.port), make_handler(args.db, args.site_dir))
    print(f"[idea-radar] Serving on http://{args.host}:{args.port} (db={args.db})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()

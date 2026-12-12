# -*- coding: utf-8 -*-
"""로컬 개발 서버 (표준 라이브러리만 사용).

실행: python server.py   (기본 포트 8790)
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from core.store import handle_health, handle_list, handle_status, handle_submit, storage_mode

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("PORT", "8790"))
HOST = os.environ.get("HOST", "127.0.0.1")
MAX_REQUEST_BYTES = 90 * 1024 * 1024

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/llms.txt": ("llms.txt", "text/plain; charset=utf-8"),
    "/agents.txt": ("agents.txt", "text/plain; charset=utf-8"),
    "/.well-known/agents.txt": ("agents.txt", "text/plain; charset=utf-8"),
    "/AGENTS.md": ("AGENTS.md", "text/markdown; charset=utf-8"),
    "/README.md": ("README.md", "text/markdown; charset=utf-8"),
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def _send(self, status, body, content_type="application/json; charset=utf-8", extra=None):
        data = body if isinstance(body, (bytes, bytearray)) else str(body).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)
        except (ConnectionAbortedError, BrokenPipeError, ConnectionResetError):
            return

    def _json(self, status, payload):
        self._send(status, json.dumps(payload, ensure_ascii=False))

    def do_GET(self):
        try:
            return self._handle_get()
        except (ConnectionAbortedError, BrokenPipeError, ConnectionResetError):
            return
        except Exception as e:
            return self._json(500, {"ok": False, "error": str(e)})

    def _handle_get(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            return self._json(*handle_health())
        if path == "/api/submissions":
            return self._json(*handle_list())
        if path in STATIC_FILES:
            fname, ctype = STATIC_FILES[path]
            target = ROOT / fname
            if target.exists():
                return self._send(200, target.read_bytes(), ctype, {"Cache-Control": "no-store"})
            return self._json(404, {"ok": False, "error": f"{fname} not found"})
        return self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        try:
            return self._handle_post()
        except (ConnectionAbortedError, BrokenPipeError, ConnectionResetError):
            return
        except Exception as e:
            return self._json(500, {"ok": False, "error": str(e)})

    def _handle_post(self):
        path = urlparse(self.path).path
        if path not in ("/api/submit", "/api/status"):
            return self._json(404, {"ok": False, "error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._json(400, {"ok": False, "error": "invalid content-length"})
        if length <= 0:
            return self._json(400, {"ok": False, "error": "빈 요청입니다."})
        if length > MAX_REQUEST_BYTES:
            return self._json(413, {"ok": False, "error": "요청이 너무 큽니다. (최대 90MB)"})
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return self._json(400, {"ok": False, "error": "JSON 형식이 올바르지 않습니다."})
        if not isinstance(payload, dict):
            return self._json(400, {"ok": False, "error": "JSON 객체여야 합니다."})
        if path == "/api/status":
            return self._json(*handle_status(payload))
        return self._json(*handle_submit(payload))


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"부산 자동화 쇼케이스: http://{HOST}:{PORT}  (저장소: {storage_mode()})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

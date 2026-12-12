# -*- coding: utf-8 -*-
"""POST /api/submit - Vercel Python 서버리스 함수."""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.store import handle_submit  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return self._json(400, {"ok": False, "error": "빈 요청입니다."})
            if length > 90 * 1024 * 1024:
                return self._json(413, {"ok": False, "error": "요청이 너무 큽니다. (최대 90MB)"})
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                return self._json(400, {"ok": False, "error": "JSON 객체여야 합니다."})
            status, result = handle_submit(payload)
            return self._json(status, result)
        except json.JSONDecodeError:
            return self._json(400, {"ok": False, "error": "JSON 형식이 올바르지 않습니다."})
        except Exception as e:
            return self._json(500, {"ok": False, "error": str(e)})

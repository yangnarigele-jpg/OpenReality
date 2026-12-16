"""Local web demo server (stdlib only) — desktop substitute for Scene A.

Endpoints:
  GET  /             demo page
  GET  /api/state    registry + device states + context
  POST /api/command  {"text": ..., "principal": ...}
  POST /api/event    normalized event (pointer.update / gesture.event / text.command)
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import Any

from .events import Event
from .orchestrator import Orchestrator


def make_handler(rt: Orchestrator):
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        server_version = "OpenReality/0.1"

        def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: Any) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

        def do_GET(self) -> None:  # noqa: N802
            if self.path in ("/", "/index.html"):
                html = resources.files("openreality").joinpath("web/index.html").read_bytes()
                self._send(200, html, "text/html; charset=utf-8")
            elif self.path == "/api/state":
                with lock:
                    self._json(200, rt.snapshot())
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length") or 0)
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                self._json(400, {"error": "invalid json"})
                return
            principal = data.get("principal", "local_user")
            with lock:
                if self.path == "/api/command":
                    res = rt.handle_text(str(data.get("text", "")), principal=principal, source="web")
                elif self.path == "/api/event":
                    res = rt.handle_event(Event(type=str(data.get("type")), source=str(data.get("source", "web")),
                                                payload=dict(data.get("payload", {})), principal=principal))
                else:
                    self._json(404, {"error": "not found"})
                    return
                res["state"] = rt.snapshot()
            self._json(200, res)

        def log_message(self, fmt: str, *args: Any) -> None:  # quieter default logging
            pass

    return Handler


def serve(rt: Orchestrator, host: str = "127.0.0.1", port: int = 8765) -> None:
    httpd = ThreadingHTTPServer((host, port), make_handler(rt))
    print(f"OpenReality 桌面演示：http://{host}:{port}/  （仅监听本机，Ctrl-C 退出）")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()

"""Tiny fake servers used to verify adapters without real hardware."""
from __future__ import annotations

import json
import socket
import struct
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def _read_remaining_length(sock: socket.socket) -> int:
    mult, value = 1, 0
    while True:
        b = sock.recv(1)
        if not b:
            raise ConnectionError
        value += (b[0] & 127) * mult
        if not b[0] & 0x80:
            return value
        mult *= 128


def _read_exact(sock: socket.socket, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError
        buf += chunk
    return buf


class FakeMqttBroker:
    """Accepts CONNECT and records QoS0 PUBLISH packets."""

    def __init__(self) -> None:
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(5)
        self.port = self.srv.getsockname()[1]
        self.published: list[tuple[str, str]] = []
        self.connects = 0
        self._stop = False
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        while not self._stop:
            try:
                conn, _ = self.srv.accept()
            except OSError:
                return
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _handle(self, conn: socket.socket) -> None:
        try:
            while True:
                hdr = conn.recv(1)
                if not hdr:
                    return
                n = _read_remaining_length(conn)
                body = _read_exact(conn, n)
                ptype = hdr[0] >> 4
                if ptype == 1:  # CONNECT
                    self.connects += 1
                    conn.sendall(bytes([0x20, 0x02, 0x00, 0x00]))
                elif ptype == 3:  # PUBLISH QoS0
                    tlen = struct.unpack("!H", body[:2])[0]
                    topic = body[2:2 + tlen].decode()
                    payload = body[2 + tlen:].decode()
                    self.published.append((topic, payload))
                elif ptype == 14:  # DISCONNECT
                    return
        except (ConnectionError, OSError):
            return
        finally:
            conn.close()

    def close(self) -> None:
        self._stop = True
        try:
            socket.create_connection(self.srv.getsockname(), timeout=1).close()
        except OSError:
            pass
        self.srv.close()


class FakeHomeAssistant:
    """Implements the small subset of the HA REST API used by the adapter."""

    def __init__(self, token: str = "test-token") -> None:
        self.token = token
        self.calls: list[tuple[str, dict]] = []
        self.states: dict[str, dict] = {}
        outer = self

        class H(BaseHTTPRequestHandler):
            def _auth_ok(self) -> bool:
                return self.headers.get("Authorization") == f"Bearer {outer.token}"

            def _reply(self, code: int, obj) -> None:
                data = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):  # noqa: N802
                if not self._auth_ok():
                    return self._reply(401, {"message": "unauthorized"})
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                outer.calls.append((self.path, body))
                eid = body.get("entity_id")
                st = outer.states.setdefault(eid, {"state": "off", "attributes": {}})
                if self.path.endswith("/turn_on"):
                    st["state"] = "on"
                    if "brightness_pct" in body:
                        st["attributes"]["brightness"] = round(body["brightness_pct"] * 255 / 100)
                elif self.path.endswith("/turn_off"):
                    st["state"] = "off"
                self._reply(200, [])

            def do_GET(self):  # noqa: N802
                if not self._auth_ok():
                    return self._reply(401, {"message": "unauthorized"})
                eid = self.path.rsplit("/", 1)[-1]
                self._reply(200, outer.states.get(eid, {"state": "off", "attributes": {}}))

            def log_message(self, *a):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

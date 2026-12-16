"""Minimal MQTT 3.1.1 publisher (stdlib only) + JSON light adapter.

Default topic scheme (compatible with a simple bridge or custom firmware):
  openreality/<ref>/set    payload: JSON command, e.g. {"state": "ON", "brightness": 128}
For WLED / other firmware, override ``payload_format`` per device in config.
"""
from __future__ import annotations

import json
import socket
import struct
from typing import Any


def _encode_remaining_length(n: int) -> bytes:
    out = bytearray()
    while True:
        digit = n % 128
        n //= 128
        if n > 0:
            digit |= 0x80
        out.append(digit)
        if n == 0:
            return bytes(out)


def _encode_str(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack("!H", len(b)) + b


class MqttClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 1883, client_id: str = "openreality",
                 username: str | None = None, password: str | None = None, timeout: float = 5.0):
        self.host, self.port = host, port
        self.client_id = client_id
        self.username, self.password = username, password
        self.timeout = timeout
        self.sock: socket.socket | None = None

    def connect(self) -> None:
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        flags = 0x02  # clean session
        payload = _encode_str(self.client_id)
        if self.username is not None:
            flags |= 0x80
            payload += _encode_str(self.username)
            if self.password is not None:
                flags |= 0x40
                payload += _encode_str(self.password)
        vh = _encode_str("MQTT") + bytes([4, flags]) + struct.pack("!H", 30)
        body = vh + payload
        self.sock.sendall(bytes([0x10]) + _encode_remaining_length(len(body)) + body)
        ack = self._recv_exact(4)
        if ack[0] != 0x20 or ack[3] != 0:
            raise ConnectionError(f"MQTT CONNACK refused: {ack!r}")

    def _recv_exact(self, n: int) -> bytes:
        assert self.sock is not None
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("MQTT connection closed")
            buf += chunk
        return buf

    def publish(self, topic: str, payload: str | bytes, retain: bool = False) -> None:
        if self.sock is None:
            self.connect()
        data = payload.encode("utf-8") if isinstance(payload, str) else payload
        body = _encode_str(topic) + data
        header = 0x30 | (0x01 if retain else 0)
        assert self.sock is not None
        self.sock.sendall(bytes([header]) + _encode_remaining_length(len(body)) + body)

    def close(self) -> None:
        if self.sock is not None:
            try:
                self.sock.sendall(bytes([0xE0, 0x00]))
            except OSError:
                pass
            self.sock.close()
            self.sock = None


class MqttAdapter:
    name = "mqtt"

    def __init__(self, client: MqttClient, topic_template: str = "openreality/{ref}/set"):
        self.client = client
        self.topic_template = topic_template
        self.cache: dict[str, dict[str, Any]] = {}

    def _payload(self, ref: str, action: str, params: dict[str, Any]) -> dict[str, Any]:
        st = self.cache.setdefault(ref, {"on": False, "brightness": 100, "color": "white"})
        if action == "turn_on":
            st["on"] = True
        elif action == "turn_off":
            st["on"] = False
        elif action == "set_brightness":
            st["brightness"] = int(params["brightness"])
            st["on"] = st["brightness"] > 0
        elif action == "set_color":
            st["color"] = params["color"]
            st["on"] = True
        elif action == "set_state":
            st.update(params)
        else:
            raise ValueError(f"mqtt adapter: unsupported action {action}")
        return {
            "state": "ON" if st["on"] else "OFF",
            "brightness": round(st["brightness"] * 255 / 100),
            "color_name": st["color"],
        }

    def apply(self, ref: str, action: str, params: dict[str, Any]) -> dict[str, Any]:
        payload = self._payload(ref, action, params)
        self.client.publish(self.topic_template.format(ref=ref), json.dumps(payload, ensure_ascii=False))
        return dict(self.cache[ref])

    def get_state(self, ref: str) -> dict[str, Any]:
        return dict(self.cache.get(ref, {}))

    def close(self) -> None:
        self.client.close()

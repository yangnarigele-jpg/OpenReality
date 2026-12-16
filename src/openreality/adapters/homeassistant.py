"""Home Assistant REST adapter (stdlib urllib).

Uses POST /api/services/<domain>/<service> with a long-lived access token.
See https://www.home-assistant.io/developers/rest_api/
The token is read from the environment (OPENREALITY_HA_TOKEN), never from git.
"""
from __future__ import annotations

import json
import urllib.request
from typing import Any

COLOR_RGB = {
    "red": [255, 0, 0], "orange": [255, 128, 0], "yellow": [255, 220, 0], "green": [0, 200, 0],
    "blue": [0, 80, 255], "purple": [150, 0, 255], "pink": [255, 105, 180], "white": [255, 255, 255],
    "warm": [255, 180, 107],
}


class HomeAssistantAdapter:
    name = "homeassistant"

    def __init__(self, base_url: str, token: str, timeout: float = 5.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.cache: dict[str, dict[str, Any]] = {}

    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(self.base_url + path, data=data, method=method)
        req.add_header("Authorization", f"Bearer {self.token}")
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None

    def call_service(self, domain: str, service: str, data: dict[str, Any]) -> Any:
        return self._request("POST", f"/api/services/{domain}/{service}", data)

    def apply(self, ref: str, action: str, params: dict[str, Any]) -> dict[str, Any]:
        domain = ref.split(".", 1)[0]
        st = self.cache.setdefault(ref, {})
        if action in ("turn_on", "set_brightness", "set_color", "set_state"):
            data: dict[str, Any] = {"entity_id": ref}
            if action == "set_brightness" or "brightness" in params:
                pct = int(params.get("brightness", 100))
                data["brightness_pct"] = pct
                st["brightness"] = pct
            if action == "set_color" or "color" in params:
                color = params.get("color", "white")
                if color in COLOR_RGB:
                    data["rgb_color"] = COLOR_RGB[color]
                st["color"] = color
            if action == "set_state" and params.get("on") is False:
                self.call_service(domain, "turn_off", {"entity_id": ref})
                st["on"] = False
                return dict(st)
            self.call_service(domain, "turn_on", data)
            st["on"] = True
        elif action == "turn_off":
            self.call_service(domain, "turn_off", {"entity_id": ref})
            st["on"] = False
        elif action == "set_volume":
            self.call_service("media_player", "volume_set", {"entity_id": ref, "volume_level": params["volume"] / 100})
            st["volume"] = params["volume"]
        elif action in ("lock", "unlock"):
            self.call_service("lock", action, {"entity_id": ref})
            st["locked"] = action == "lock"
        else:
            raise ValueError(f"home assistant adapter: unsupported action {action}")
        return dict(st)

    def get_state(self, ref: str) -> dict[str, Any]:
        s = self._request("GET", f"/api/states/{ref}")
        attrs = s.get("attributes", {})
        out: dict[str, Any] = {"on": s.get("state") == "on", "raw_state": s.get("state")}
        if "brightness" in attrs and attrs["brightness"] is not None:
            out["brightness"] = round(attrs["brightness"] * 100 / 255)
        return out

    def close(self) -> None:
        pass

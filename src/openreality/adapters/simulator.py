"""In-memory simulated devices so the prototype runs without any hardware."""
from __future__ import annotations

import copy
from typing import Any


class SimulatorAdapter:
    name = "simulator"

    def __init__(self) -> None:
        self.states: dict[str, dict[str, Any]] = {}
        self.log: list[dict[str, Any]] = []

    def _state(self, ref: str) -> dict[str, Any]:
        if ref not in self.states:
            if ref.startswith("speaker."):
                self.states[ref] = {"volume": 30}
            elif ref.startswith("lock."):
                self.states[ref] = {"locked": True}
            else:
                self.states[ref] = {"on": False, "brightness": 100, "color": "white"}
        return self.states[ref]

    def apply(self, ref: str, action: str, params: dict[str, Any]) -> dict[str, Any]:
        s = self._state(ref)
        if action == "turn_on":
            s["on"] = True
            if "brightness" in params:
                s["brightness"] = int(params["brightness"])
        elif action == "turn_off":
            s["on"] = False
        elif action == "set_brightness":
            s["brightness"] = max(0, min(100, int(params["brightness"])))
            s["on"] = s["brightness"] > 0
        elif action == "set_color":
            s["color"] = params["color"]
            s["on"] = True
        elif action == "set_state":
            s.update({k: v for k, v in params.items() if k in {"on", "brightness", "color"}})
        elif action == "set_volume":
            s["volume"] = max(0, min(100, int(params["volume"])))
        elif action == "lock":
            s["locked"] = True
        elif action == "unlock":
            s["locked"] = False
        elif action == "effect":
            s.setdefault("effects", []).append(params.get("name"))
        else:
            raise ValueError(f"simulator: unsupported action {action}")
        self.log.append({"ref": ref, "action": action, "params": dict(params)})
        return copy.deepcopy(s)

    def get_state(self, ref: str) -> dict[str, Any]:
        return copy.deepcopy(self._state(ref))

    def close(self) -> None:
        pass

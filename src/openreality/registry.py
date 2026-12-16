"""Device and room registry loaded from a JSON config (vendor-neutral)."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Room:
    id: str
    name: str
    aliases: list[str] = field(default_factory=list)


@dataclass
class Device:
    id: str
    name: str
    kind: str
    room: str | None
    aliases: list[str]
    capabilities: list[str]
    critical: bool
    position: dict[str, float] | None
    binding: dict[str, str]


class Registry:
    def __init__(self, data: dict[str, Any]):
        self.rooms = {r["id"]: Room(r["id"], r["name"], r.get("aliases", [])) for r in data.get("rooms", [])}
        self.devices: dict[str, Device] = {}
        for d in data.get("devices", []):
            self.devices[d["id"]] = Device(
                id=d["id"],
                name=d["name"],
                kind=d.get("kind", "generic"),
                room=d.get("room"),
                aliases=d.get("aliases", []),
                capabilities=d.get("capabilities", []),
                critical=bool(d.get("critical", False)),
                position=d.get("position"),
                binding=d.get("binding", {"adapter": "simulator", "ref": d["id"]}),
            )
        self.orb_home: str | None = (data.get("orb") or {}).get("home")

    @classmethod
    def load(cls, path: str | Path) -> "Registry":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    # ---- lookups -----------------------------------------------------
    def room_name(self, room_id: str | None) -> str:
        r = self.rooms.get(room_id or "")
        return r.name if r else (room_id or "")

    def find_rooms(self, text: str) -> list[tuple[int, int, str]]:
        """Return (start, end, room_id) spans of room mentions in text."""
        spans: list[tuple[int, int, str]] = []
        for rid, room in self.rooms.items():
            for alias in sorted(set(room.aliases + [room.name]), key=len, reverse=True):
                a = alias.lower()
                start = 0
                while a and (i := text.find(a, start)) >= 0:
                    spans.append((i, i + len(a), rid))
                    start = i + len(a)
        return _dedupe_spans(spans)

    def find_devices(self, text: str) -> list[tuple[int, int, str]]:
        spans: list[tuple[int, int, str]] = []
        for did, dev in self.devices.items():
            for alias in sorted(set(dev.aliases + [dev.name, dev.id]), key=len, reverse=True):
                a = alias.lower()
                start = 0
                while a and (i := text.find(a, start)) >= 0:
                    spans.append((i, i + len(a), did))
                    start = i + len(a)
        return _dedupe_spans(spans)

    def lights_in_room(self, room_id: str) -> list[Device]:
        return [d for d in self.devices.values() if d.room == room_id and d.kind.startswith("light")]

    def all_lights(self) -> list[Device]:
        return [d for d in self.devices.values() if d.kind.startswith("light")]

    def positioned_lights(self) -> list[Device]:
        return [d for d in self.all_lights() if d.position]

    def nearest_light(self, x: float, y: float, exclude: set[str] | None = None) -> Device | None:
        exclude = exclude or set()
        best, best_d = None, math.inf
        for d in self.positioned_lights():
            if d.id in exclude:
                continue
            dist = math.hypot(d.position["x"] - x, d.position["y"] - y)  # type: ignore[index]
            if dist < best_d:
                best, best_d = d, dist
        return best

    def to_public(self) -> dict[str, Any]:
        return {
            "rooms": [{"id": r.id, "name": r.name} for r in self.rooms.values()],
            "devices": [
                {
                    "id": d.id,
                    "name": d.name,
                    "kind": d.kind,
                    "room": d.room,
                    "capabilities": d.capabilities,
                    "critical": d.critical,
                    "position": d.position,
                    "adapter": d.binding.get("adapter"),
                }
                for d in self.devices.values()
            ],
        }


def _dedupe_spans(spans: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    """Keep longest non-overlapping spans, ordered by position."""
    spans = sorted(spans, key=lambda s: (-(s[1] - s[0]), s[0]))
    kept: list[tuple[int, int, str]] = []
    for s in spans:
        if any(not (s[1] <= k[0] or s[0] >= k[1]) for k in kept):
            continue
        kept.append(s)
    return sorted(kept, key=lambda s: s[0])

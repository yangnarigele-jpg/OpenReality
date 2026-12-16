"""Short-lived spatial interaction context used for multimodal fusion.

Holds the latest pointing/selection signal (hand pointer, gaze, mouse in the
desktop demo) and the grasp state of the virtual orb. Phase 2/4 will feed this
from gesture recognition and AR; the fusion rules stay the same.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Pointer:
    x: float
    y: float
    source: str
    ts: float = field(default_factory=time.time)
    confidence: float = 1.0


class InteractionContext:
    def __init__(self, pointer_ttl_s: float = 8.0):
        self.pointer_ttl_s = pointer_ttl_s
        self.pointer: Pointer | None = None
        self.orb_holder: str | None = None  # device id where the orb currently "lives"
        self.orb_grabbed_by: str | None = None

    def set_pointer(self, x: float, y: float, source: str = "mouse", confidence: float = 1.0) -> Pointer:
        self.pointer = Pointer(float(x), float(y), source, confidence=confidence)
        return self.pointer

    def fresh_pointer(self, now: float | None = None) -> Pointer | None:
        if self.pointer is None:
            return None
        now = time.time() if now is None else now
        if now - self.pointer.ts > self.pointer_ttl_s:
            return None
        return self.pointer

    def to_dict(self) -> dict[str, Any]:
        p = self.pointer
        return {
            "pointer": None if p is None else {"x": p.x, "y": p.y, "source": p.source, "age_s": round(time.time() - p.ts, 2),
                                               "fresh": self.fresh_pointer() is not None},
            "orb_holder": self.orb_holder,
            "orb_grabbed_by": self.orb_grabbed_by,
        }

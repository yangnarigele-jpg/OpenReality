"""Normalized interaction events shared by all input modules."""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Event:
    """A normalized event on the OpenReality bus.

    type examples: "voice.final", "text.command", "gesture.event",
    "pointer.update", "presence.update", "system.estop".
    """

    type: str
    source: str
    payload: dict[str, Any] = field(default_factory=dict)
    principal: str = "local_user"
    ts: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    confidence: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "ts": self.ts,
            "type": self.type,
            "source": self.source,
            "principal": self.principal,
            "confidence": self.confidence,
            "payload": self.payload,
        }

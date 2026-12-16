"""Device adapter interface: the only path from OpenReality to physical devices."""
from __future__ import annotations

from typing import Any, Protocol


class DeviceAdapter(Protocol):
    name: str

    def apply(self, ref: str, action: str, params: dict[str, Any]) -> dict[str, Any]:
        """Apply an action to a device reference. Return the resulting state."""
        ...

    def get_state(self, ref: str) -> dict[str, Any]:
        ...

    def close(self) -> None:
        ...

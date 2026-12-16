"""Safety & privacy gate: permissions, confirmation for critical actions, emergency stop.

Every action that can change the physical world must pass through this gate.
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .registry import Device

DEFAULT_POLICY: dict[str, Any] = {
    "principals": {
        "local_user": {"allow": ["*"], "deny": []},
        "guest": {"allow": ["light.*", "speaker.*", "orb.*", "query.*"], "deny": ["lock.*"]},
    },
    "confirm_critical": True,
    "confirmation_timeout_s": 30,
}


@dataclass
class PendingConfirmation:
    token: str
    principal: str
    actions: list[dict[str, Any]]
    summary: str
    created: float = field(default_factory=time.time)


class SafetyGate:
    def __init__(self, policy: dict[str, Any] | None = None, audit_path: str | Path | None = None):
        self.policy = policy or DEFAULT_POLICY
        self.estop_active = False
        self.pending: dict[str, PendingConfirmation] = {}
        self.audit_path = Path(audit_path) if audit_path else None
        self.audit: list[dict[str, Any]] = []

    @classmethod
    def load(cls, path: str | Path | None, audit_path: str | Path | None = None) -> "SafetyGate":
        policy = None
        if path and Path(path).exists():
            policy = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(policy, audit_path)

    def log(self, event: str, **data: Any) -> None:
        rec = {"ts": time.time(), "event": event, **data}
        self.audit.append(rec)
        if self.audit_path:
            with self.audit_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # ---- permissions ---------------------------------------------------
    @staticmethod
    def _match(pattern: str, perm: str) -> bool:
        if pattern == "*" or pattern == perm:
            return True
        if pattern.endswith(".*"):
            return perm.startswith(pattern[:-1])
        return False

    def permitted(self, principal: str, permission: str) -> bool:
        p = self.policy.get("principals", {}).get(principal)
        if p is None:
            return False
        if any(self._match(d, permission) for d in p.get("deny", [])):
            return False
        return any(self._match(a, permission) for a in p.get("allow", []))

    def check_device(self, principal: str, device: Device, action: str) -> tuple[bool, str]:
        perm = f"{device.kind.split('_')[0]}.{action}"
        if not self.permitted(principal, perm):
            self.log("denied", principal=principal, device=device.id, action=action)
            return False, f"权限不足：{principal} 无权对 {device.name} 执行 {action}"
        return True, ""

    def needs_confirmation(self, device: Device) -> bool:
        return bool(device.critical and self.policy.get("confirm_critical", True))

    # ---- confirmation ---------------------------------------------------
    def request_confirmation(self, principal: str, actions: list[dict[str, Any]], summary: str) -> PendingConfirmation:
        pc = PendingConfirmation(uuid.uuid4().hex[:8], principal, actions, summary)
        self.pending[pc.token] = pc
        self.log("confirmation_requested", token=pc.token, principal=principal, summary=summary)
        return pc

    def pop_confirmation(self, principal: str) -> PendingConfirmation | None:
        timeout = float(self.policy.get("confirmation_timeout_s", 30))
        now = time.time()
        for token, pc in list(self.pending.items()):
            if now - pc.created > timeout:
                self.pending.pop(token, None)
                self.log("confirmation_expired", token=token)
        mine = [pc for pc in self.pending.values() if pc.principal == principal]
        if not mine:
            return None
        pc = sorted(mine, key=lambda p: p.created)[-1]
        self.pending.pop(pc.token, None)
        return pc

    # ---- emergency stop -------------------------------------------------
    def estop(self, principal: str) -> None:
        self.estop_active = True
        self.pending.clear()
        self.log("estop", principal=principal)

    def clear_estop(self, principal: str) -> None:
        self.estop_active = False
        self.log("estop_cleared", principal=principal)

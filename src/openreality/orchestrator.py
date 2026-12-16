"""AI orchestration engine (Phase 1): intent -> grounding -> plan -> safety -> adapters.

The "fusion" step resolves deictic references such as 「把它扔到那边」 by combining
the utterance with the most recent spatial pointer (hand/gaze/mouse).
"""
from __future__ import annotations

import time
from typing import Any

from .context import InteractionContext
from .events import Event
from .nlu import Intent, RuleParser
from .registry import Device, Registry
from .safety import SafetyGate




class Orchestrator:
    def __init__(self, registry: Registry, adapters: dict[str, Any], safety: SafetyGate,
                 context: InteractionContext | None = None, effect_delay_s: float = 0.0):
        self.registry = registry
        self.adapters = adapters
        self.safety = safety
        self.ctx = context or InteractionContext()
        self.parser = RuleParser(registry)
        self.effect_delay_s = effect_delay_s
        self.ctx.orb_holder = registry.orb_home
        self.last_light: str | None = registry.orb_home
        self.history: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    def handle_text(self, text: str, principal: str = "local_user", source: str = "cli") -> dict[str, Any]:
        return self.handle_event(Event(type="text.command", source=source, payload={"text": text}, principal=principal))

    def handle_event(self, event: Event) -> dict[str, Any]:
        if event.type in ("text.command", "voice.final"):
            text = str(event.payload.get("text", ""))
            intents = self.parser.parse(text)
            replies: list[str] = []
            results: list[dict[str, Any]] = []
            effects: list[dict[str, Any]] = []
            ok = True
            for intent in intents:
                r = self._dispatch(intent, event)
                ok = ok and r.get("ok", False)
                if r.get("reply"):
                    replies.append(r["reply"])
                results.extend(r.get("actions", []))
                effects.extend(r.get("effects", []))
            out = {
                "ok": ok,
                "input": text,
                "intents": [i.to_dict() for i in intents],
                "reply": "；".join(replies),
                "actions": results,
                "effects": effects,
            }
        elif event.type == "pointer.update":
            p = event.payload
            self.ctx.set_pointer(p["x"], p["y"], p.get("source", event.source), event.confidence)
            out = {"ok": True, "reply": "", "context": self.ctx.to_dict()}
        elif event.type == "gesture.event":
            out = self._handle_gesture(event)
        else:
            out = {"ok": False, "reply": f"不支持的事件类型 {event.type}"}
        out["event"] = event.to_dict()
        self.history.append(out)
        return out

    # ------------------------------------------------------------------
    def _handle_gesture(self, event: Event) -> dict[str, Any]:
        g = event.payload.get("gesture")
        if g == "grab":
            self.ctx.orb_grabbed_by = event.payload.get("hand", "right")
            return {"ok": True, "reply": "已抓取光球", "effects": [{"type": "orb.grabbed"}]}
        if g in ("release", "open_palm"):
            self.ctx.orb_grabbed_by = None
            return {"ok": True, "reply": "已释放光球", "effects": [{"type": "orb.released"}]}
        return {"ok": False, "reply": f"未知手势 {g}"}

    def _dispatch(self, intent: Intent, event: Event) -> dict[str, Any]:
        name, principal = intent.name, event.principal
        if name == "estop":
            self.safety.estop(principal)
            return {"ok": True, "reply": "已紧急停止：所有设备操作被阻止，输入「解除急停」恢复"}
        if name == "estop_clear":
            self.safety.clear_estop(principal)
            return {"ok": True, "reply": "已解除紧急停止"}
        if name == "confirm":
            return self._confirm(principal)
        if name == "cancel":
            pc = self.safety.pop_confirmation(principal)
            return {"ok": True, "reply": "已取消待确认操作" if pc else "没有待确认的操作"}
        if name == "status":
            return {"ok": True, "reply": self._status_text()}
        if name == "help":
            return {"ok": True, "reply": HELP_TEXT}
        if name == "empty":
            return {"ok": False, "reply": ""}
        if name == "unknown":
            return {"ok": False, "reply": f"没有理解「{intent.slots.get('clause', intent.raw)}」，可以说「帮助」查看示例"}

        if self.safety.estop_active:
            self.safety.log("blocked_by_estop", intent=intent.to_dict(), principal=principal)
            return {"ok": False, "reply": "紧急停止生效中，已阻止该操作"}

        if name.startswith("light."):
            return self._light(intent, principal)
        if name.startswith("volume."):
            return self._volume(intent, principal)
        if name == "lock.set":
            return self._lock(intent, principal)
        if name.startswith("orb."):
            return self._orb(intent, event)
        return {"ok": False, "reply": f"未实现的意图 {name}"}

    # ---- target resolution ---------------------------------------------
    def _resolve_lights(self, slots: dict[str, Any], principal: str) -> tuple[list[Device], str | None]:
        if slots.get("device_ids"):
            devs = [self.registry.devices[d] for d in slots["device_ids"] if d in self.registry.devices]
            devs = [d for d in devs if d.kind.startswith("light")]
            if devs:
                return devs, None
        if slots.get("all"):
            return self.registry.all_lights(), None
        if slots.get("room_ids"):
            out: list[Device] = []
            for r in slots["room_ids"]:
                out.extend(self.registry.lights_in_room(r))
            return out, None if out else "该房间没有已登记的灯"
        if self.last_light and self.last_light in self.registry.devices:
            return [self.registry.devices[self.last_light]], None
        # No target: use the room of the light currently holding the orb, else fail.
        return [], "请说明要控制哪盏灯（例如「客厅灯」）"

    # ---- execution --------------------------------------------------------
    def _apply(self, dev: Device, action: str, params: dict[str, Any], principal: str) -> dict[str, Any]:
        adapter_name = dev.binding.get("adapter", "simulator")
        adapter = self.adapters.get(adapter_name)
        if adapter is None:
            return {"device": dev.id, "action": action, "ok": False, "error": f"适配器 {adapter_name} 未启用"}
        try:
            state = adapter.apply(dev.binding.get("ref", dev.id), action, params)
            self.safety.log("action", principal=principal, device=dev.id, action=action, params=params, adapter=adapter_name)
            return {"device": dev.id, "name": dev.name, "action": action, "params": params, "ok": True,
                    "state": state, "adapter": adapter_name}
        except Exception as exc:  # adapter/network errors must not crash the loop
            self.safety.log("action_failed", device=dev.id, action=action, error=str(exc))
            return {"device": dev.id, "name": dev.name, "action": action, "ok": False, "error": str(exc)}

    def _execute_checked(self, dev: Device, action: str, params: dict[str, Any], principal: str,
                         permission_action: str) -> dict[str, Any]:
        allowed, reason = self.safety.check_device(principal, dev, permission_action)
        if not allowed:
            return {"device": dev.id, "name": dev.name, "action": action, "ok": False, "error": reason}
        if self.safety.needs_confirmation(dev):
            pc = self.safety.request_confirmation(principal, [{"device": dev.id, "action": action, "params": params}],
                                                  f"{dev.name} {action}")
            return {"device": dev.id, "name": dev.name, "action": action, "ok": False, "pending_confirmation": pc.token}
        return self._apply(dev, action, params, principal)

    @staticmethod
    def _summarize(results: list[dict[str, Any]], verb: str) -> tuple[bool, str]:
        done = [r["name"] for r in results if r.get("ok")]
        pending = [r["name"] for r in results if r.get("pending_confirmation")]
        failed = [f"{r.get('name', r['device'])}（{r.get('error')}）" for r in results if not r.get("ok") and not r.get("pending_confirmation")]
        parts = []
        if done:
            parts.append(f"已{verb}：" + "、".join(done))
        if pending:
            parts.append("需要确认：" + "、".join(pending) + "。请说「确认」执行，或「取消」放弃")
        if failed:
            parts.append("失败：" + "、".join(failed))
        return bool(done) and not failed, "；".join(parts) or "没有执行任何操作"

    # ---- lights -------------------------------------------------------------
    def _light(self, intent: Intent, principal: str) -> dict[str, Any]:
        devs, err = self._resolve_lights(intent.slots, principal)
        if not devs:
            return {"ok": False, "reply": err or "没有找到目标灯"}
        results = []
        for d in devs:
            cur = self._current_state(d)
            if intent.name == "light.on":
                results.append(self._execute_checked(d, "turn_on", {}, principal, "turn_on"))
            elif intent.name == "light.off":
                results.append(self._execute_checked(d, "turn_off", {}, principal, "turn_off"))
            elif intent.name == "light.brightness":
                results.append(self._execute_checked(d, "set_brightness", {"brightness": intent.slots["brightness"]}, principal, "brightness"))
            elif intent.name == "light.adjust":
                base = int(cur.get("brightness", 100)) if cur.get("on", False) else 0
                new = max(1, min(100, base + int(intent.slots["delta"])))
                results.append(self._execute_checked(d, "set_brightness", {"brightness": new}, principal, "brightness"))
            elif intent.name == "light.color":
                if "color" not in d.capabilities:
                    results.append({"device": d.id, "name": d.name, "action": "set_color", "ok": False, "error": "该灯不支持调色"})
                    continue
                results.append(self._execute_checked(d, "set_color", {"color": intent.slots["color"]}, principal, "color"))
        if len(devs) == 1:
            self.last_light = devs[0].id
        verb = {"light.on": "打开", "light.off": "关闭", "light.brightness": "调节亮度", "light.adjust": "调节亮度",
                "light.color": "调色"}[intent.name]
        ok, reply = self._summarize(results, verb)
        return {"ok": ok, "reply": reply, "actions": results}

    def _current_state(self, d: Device) -> dict[str, Any]:
        adapter = self.adapters.get(d.binding.get("adapter", "simulator"))
        try:
            return adapter.get_state(d.binding.get("ref", d.id)) if adapter else {}
        except Exception:
            return {}

    # ---- speakers ----------------------------------------------------------
    def _volume(self, intent: Intent, principal: str) -> dict[str, Any]:
        ids = [i for i in intent.slots.get("device_ids", []) if self.registry.devices[i].kind == "speaker"]
        if not ids:
            ids = [d.id for d in self.registry.devices.values() if d.kind == "speaker"][:1]
        results = []
        for i in ids:
            d = self.registry.devices[i]
            if intent.name == "volume.set":
                vol = int(intent.slots["volume"])
            else:
                vol = int(self._current_state(d).get("volume", 30)) + int(intent.slots["delta"])
            results.append(self._execute_checked(d, "set_volume", {"volume": max(0, min(100, vol))}, principal, "volume"))
        ok, reply = self._summarize(results, "调节音量")
        return {"ok": ok, "reply": reply, "actions": results}

    # ---- locks (critical) ------------------------------------------------------
    def _lock(self, intent: Intent, principal: str) -> dict[str, Any]:
        ids = [i for i in intent.slots.get("device_ids", []) if self.registry.devices[i].kind == "lock"]
        if not ids:
            ids = [d.id for d in self.registry.devices.values() if d.kind == "lock"]
        locked = bool(intent.slots["locked"])
        results = [self._execute_checked(self.registry.devices[i], "lock" if locked else "unlock", {}, principal,
                                         "lock" if locked else "unlock") for i in ids]
        ok, reply = self._summarize(results, "锁上" if locked else "解锁")
        return {"ok": ok or any(r.get("pending_confirmation") for r in results), "reply": reply, "actions": results}

    def _confirm(self, principal: str) -> dict[str, Any]:
        pc = self.safety.pop_confirmation(principal)
        if pc is None:
            return {"ok": False, "reply": "没有待确认的操作"}
        if self.safety.estop_active:
            return {"ok": False, "reply": "紧急停止生效中，已阻止该操作"}
        results = [self._apply(self.registry.devices[a["device"]], a["action"], a["params"], principal) for a in pc.actions]
        self.safety.log("confirmed", token=pc.token, principal=principal)
        ok, reply = self._summarize(results, "执行")
        return {"ok": ok, "reply": reply, "actions": results}

    # ---- orb (scene A) -----------------------------------------------------------
    def _orb(self, intent: Intent, event: Event) -> dict[str, Any]:
        principal = event.principal
        if intent.name == "orb.grab":
            self.ctx.orb_grabbed_by = "voice"
            return {"ok": True, "reply": "已抓取光球", "effects": [{"type": "orb.grabbed"}]}
        if intent.name == "orb.release":
            self.ctx.orb_grabbed_by = None
            return {"ok": True, "reply": "已释放光球", "effects": [{"type": "orb.released"}]}

        slots = intent.slots
        source_id = self.ctx.orb_holder
        dest: Device | None = None
        how = ""
        if slots.get("dest_device"):
            dest = self.registry.devices[slots["dest_device"]]
            how = "语音指定设备"
        elif slots.get("dest_room"):
            lights = self.registry.lights_in_room(slots["dest_room"])
            dest = lights[0] if lights else None
            how = "语音指定房间"
        elif slots.get("dest_deictic"):
            ptr = self.ctx.fresh_pointer()
            if ptr is None:
                return {"ok": False, "reply": "「那边」需要指向信息：请先指向目标位置（手势/视线/鼠标），或直接说出房间名"}
            dest = self.registry.nearest_light(ptr.x, ptr.y, exclude={source_id} if source_id else set())
            how = f"指示代词 + 指向（{ptr.source} @ {ptr.x:.2f},{ptr.y:.2f}）"
        else:
            return {"ok": False, "reply": "要把它扔到哪里？请说出目标，或指向目标后说「那边」"}
        if dest is None:
            return {"ok": False, "reply": "没有找到可以承接光效的灯"}
        if dest.id == source_id:
            return {"ok": False, "reply": f"光球已经在{dest.name}"}

        src = self.registry.devices.get(source_id) if source_id else None
        carried = dict(self._current_state(src)) if src else {}
        if getattr(self.ctx, "orb_color", None):
            carried["color"] = self.ctx.orb_color
        elif carried.get("color"):
            self.ctx.orb_color = carried["color"]
        results = []
        if src is not None:
            results.append(self._execute_checked(src, "turn_off", {}, principal, "turn_off"))
        params = {"on": True, "brightness": int(carried.get("brightness", 100) or 100)}
        if carried.get("color") and "color" in dest.capabilities:
            params["color"] = carried["color"]
        if not carried.get("on", False) and "color" not in params:
            params["color"] = "warm"
        if "color" in params:
            self.ctx.orb_color = params["color"]
        results.append(self._execute_checked(dest, "set_state", params, principal, "turn_on"))
        ok = all(r.get("ok") for r in results)
        if ok:
            self.ctx.orb_holder = dest.id
            self.ctx.orb_grabbed_by = None
            self.last_light = dest.id
        src_name = src.name if src else "原位置"
        effect = {
            "type": "orb.transfer",
            "from": {"device": src.id if src else None, "position": src.position if src else None},
            "to": {"device": dest.id, "position": dest.position},
            "color": params.get("color"),
            "resolved_by": how,
            "duration_ms": 1200,
        }
        reply = f"已将光效从{src_name}转移到{dest.name}（依据：{how}）" if ok else self._summarize(results, "转移")[1]
        return {"ok": ok, "reply": reply, "actions": results, "effects": [effect]}

    # ---- status ----------------------------------------------------------------
    def _status_text(self) -> str:
        lines = []
        for d in self.registry.devices.values():
            st = self._current_state(d)
            lines.append(f"{d.name}[{d.id}] {st}")
        lines.append(f"光球位置: {self.ctx.orb_holder}; 急停: {'是' if self.safety.estop_active else '否'}")
        return "\n".join(lines)

    def snapshot(self) -> dict[str, Any]:
        devices = [{**pub, "state": self._current_state(self.registry.devices[pub["id"]])}
                   for pub in self.registry.to_public()["devices"]]
        return {
            "rooms": self.registry.to_public()["rooms"],
            "devices": devices,
            "context": self.ctx.to_dict(),
            "estop": self.safety.estop_active,
            "pending_confirmations": [pc.summary for pc in self.safety.pending.values()],
        }


HELP_TEXT = (
    "示例：打开客厅灯 | 关闭所有灯 | 把卧室灯调到百分之三十 | 客厅灯调亮一点 | 把厨房灯带变成蓝色 | "
    "抓起光球 | 把它扔到卧室 | （指向某处后）把它扔到那边 | 把音量调到 20 | 解锁门锁 -> 确认 | 紧急停止 | 状态"
)

"""Rule-based Chinese/English intent parser for Phase 1.

Why rules first: deterministic, zero dependencies, fully local, and easy to
test. An LLM planner (local via Ollama, or cloud) can later replace or sit in
front of this parser behind the same ``parse()`` contract, while the safety
layer still validates every action.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .registry import Registry

CN_DIGITS = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}

COLORS = {
    "红": "red", "red": "red",
    "橙": "orange", "orange": "orange",
    "黄": "yellow", "yellow": "yellow",
    "绿": "green", "green": "green",
    "蓝": "blue", "blue": "blue",
    "紫": "purple", "purple": "purple",
    "粉": "pink", "pink": "pink",
    "白": "white", "white": "white",
    "暖": "warm", "warm": "warm",
}

DEICTIC = ["那边", "那里", "那儿", "这边", "这儿", "这里", "那个位置", "那个地方", "over there", "there", "here"]
PRONOUN = ["它", "这个", "那个", "光球", "球", "it", "this", "that"]
TRANSFER_VERBS = ["扔", "抛", "丢", "投", "移", "放", "送", "搬", "带", "throw", "toss", "move", "put", "send", "cast"]
GRAB_VERBS = ["抓", "拿", "握", "grab", "pick up", "take"]
RELEASE_VERBS = ["松手", "放开", "释放", "放下", "release", "let go", "drop"]


@dataclass
class Intent:
    name: str
    slots: dict[str, Any] = field(default_factory=dict)
    raw: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "slots": self.slots, "raw": self.raw}


def cn_to_int(s: str) -> int | None:
    if s.isdigit():
        return int(s)
    if not s or any(c not in CN_DIGITS and c not in "十百" for c in s):
        return None
    total, num = 0, 0
    for c in s:
        if c in CN_DIGITS:
            num = CN_DIGITS[c]
        elif c == "十":
            total += (num or 1) * 10
            num = 0
        elif c == "百":
            total += (num or 1) * 100
            num = 0
    return total + num


def parse_percent(text: str) -> int | None:
    m = re.search(r"(\d{1,3})\s*%", text)
    if not m:
        m = re.search(r"百分之\s*([0-9]+|[零一二两三四五六七八九十百]+)", text)
    if not m:
        m = re.search(r"([0-9]+|[零一二两三四五六七八九十百]+)\s*(?:%|％)", text)
    if not m:
        m = re.search(r"(?:亮度|音量|声音|brightness|volume)\D{0,4}?(\d{1,3})\b", text)
    if not m:
        m = re.search(r"(?:调到|设为|设置为|set to|to)\s*(\d{1,3})\b", text)
    if not m:
        return None
    v = cn_to_int(m.group(1))
    if v is None:
        return None
    return max(0, min(100, v))


def normalize(text: str) -> str:
    t = text.strip().lower()
    t = t.replace("％", "%")
    return t


def _contains_any(text: str, words: list[str]) -> bool:
    return any(w in text for w in words)


def split_clauses(text: str) -> list[str]:
    parts = re.split(r"[，,。;；]|然后|接着|并且|并|再把|再| and then | then | and ", text)
    return [p.strip() for p in parts if p and p.strip()]


class RuleParser:
    def __init__(self, registry: Registry):
        self.registry = registry

    def parse(self, text: str) -> list[Intent]:
        t = normalize(text)
        if not t:
            return [Intent("empty", raw=text)]
        # Global commands first (not split)
        if _contains_any(t, ["解除急停", "解除紧急停止", "恢复运行", "resume"]):
            return [Intent("estop_clear", raw=text)]
        if _contains_any(t, ["紧急停止", "急停", "emergency stop", "e-stop", "estop"]):
            return [Intent("estop", raw=text)]
        if t in {"确认", "确定", "是的", "好的确认", "yes", "confirm", "ok confirm", "confirmed"}:
            return [Intent("confirm", raw=text)]
        if t in {"取消", "不要", "算了", "no", "cancel"}:
            return [Intent("cancel", raw=text)]
        if _contains_any(t, ["状态", "status", "列出设备", "list devices"]):
            return [Intent("status", raw=text)]
        if t in {"帮助", "help", "?"}:
            return [Intent("help", raw=text)]
        intents: list[Intent] = []
        for clause in split_clauses(t):
            intents.extend(self._parse_clause(clause, text))
        return intents or [Intent("unknown", raw=text)]

    def _targets(self, clause: str) -> dict[str, Any]:
        devs = self.registry.find_devices(clause)
        rooms = self.registry.find_rooms(clause)
        slots: dict[str, Any] = {}
        if devs:
            slots["device_ids"] = list(dict.fromkeys(d[2] for d in devs))
        if rooms:
            slots["room_ids"] = list(dict.fromkeys(r[2] for r in rooms))
        if _contains_any(clause, ["所有", "全部", "全屋", "all lights", "all the lights", "every light"]):
            slots["all"] = True
        return slots

    def _parse_clause(self, c: str, raw: str) -> list[Intent]:
        # ---- orb interactions (scene A) ----
        if _contains_any(c, TRANSFER_VERBS) and (_contains_any(c, PRONOUN) or "光" in c or "orb" in c or "light" in c and "move" in c):
            slots: dict[str, Any] = {}
            rooms = self.registry.find_rooms(c)
            devs = self.registry.find_devices(c)
            # destination: prefer a room/device mentioned after the verb
            verb_pos = min((c.find(v) for v in TRANSFER_VERBS if v in c), default=0)
            dest_devs = [d for d in devs if d[0] > verb_pos]
            dest_rooms = [r for r in rooms if r[0] > verb_pos]
            if dest_devs:
                slots["dest_device"] = dest_devs[-1][2]
            elif dest_rooms:
                slots["dest_room"] = dest_rooms[-1][2]
            elif _contains_any(c, DEICTIC):
                slots["dest_deictic"] = True
            else:
                slots["dest_missing"] = True
            return [Intent("orb.transfer", slots, raw)]
        if _contains_any(c, GRAB_VERBS) and (_contains_any(c, PRONOUN) or "光" in c or "orb" in c):
            return [Intent("orb.grab", {}, raw)]
        if _contains_any(c, RELEASE_VERBS):
            return [Intent("orb.release", {}, raw)]

        # ---- locks (critical) ----
        if "锁" in c or "lock" in c:
            slots = self._targets(c)
            if _contains_any(c, ["解锁", "开锁", "打开", "unlock"]):
                return [Intent("lock.set", {**slots, "locked": False}, raw)]
            if _contains_any(c, ["锁上", "上锁", "锁门", "锁定", "lock"]):
                return [Intent("lock.set", {**slots, "locked": True}, raw)]

        # ---- speakers ----
        if _contains_any(c, ["音量", "声音", "volume"]):
            slots = self._targets(c)
            pct = parse_percent(c)
            if pct is not None:
                return [Intent("volume.set", {**slots, "volume": pct}, raw)]
            if _contains_any(c, ["大", "高", "响", "up", "louder", "increase"]):
                return [Intent("volume.adjust", {**slots, "delta": 10}, raw)]
            if _contains_any(c, ["小", "低", "轻", "down", "quieter", "decrease"]):
                return [Intent("volume.adjust", {**slots, "delta": -10}, raw)]

        # ---- lights ----
        is_light_ctx = ("灯" in c or "光" in c or "light" in c or "lamp" in c or bool(self.registry.find_devices(c))
                        or _contains_any(c, ["它", "把它"]))
        for key, color in COLORS.items():
            if (key + "色" in c) or (key in c and ("变" in c or "成" in c or "调" in c)) or (
                key == color and re.search(rf"\b{color}\b", c)
            ):
                if is_light_ctx or self.registry.find_rooms(c):
                    return [Intent("light.color", {**self._targets(c), "color": color}, raw)]
        pct = parse_percent(c)
        if pct is not None and (is_light_ctx or "亮度" in c or "brightness" in c):
            return [Intent("light.brightness", {**self._targets(c), "brightness": pct}, raw)]
        if _contains_any(c, ["调亮", "亮一点", "亮一些", "更亮", "brighten", "brighter"]):
            return [Intent("light.adjust", {**self._targets(c), "delta": 20}, raw)]
        if _contains_any(c, ["调暗", "暗一点", "暗一些", "更暗", "dim", "darker"]):
            return [Intent("light.adjust", {**self._targets(c), "delta": -20}, raw)]
        if _contains_any(c, ["关闭", "关掉", "关上", "关灯", "熄灭", "turn off", "switch off", "shut off"]) or re.search(r"关.*灯", c) or re.fullmatch(r"关.*", c):
            return [Intent("light.off", self._targets(c), raw)]
        if _contains_any(c, ["打开", "开启", "开灯", "点亮", "turn on", "switch on"]) or re.search(r"开.*灯", c) or re.fullmatch(r"开.*", c):
            return [Intent("light.on", self._targets(c), raw)]
        return [Intent("unknown", {"clause": c}, raw)]

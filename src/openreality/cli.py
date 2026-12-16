"""Command-line entry point.

Examples:
  python -m openreality repl
  python -m openreality say "打开客厅灯" "把它扔到卧室"
  python -m openreality demo-scene-a
  python -m openreality serve --port 8765
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .app import build_runtime
from .events import Event

SCENE_A_SCRIPT: list[tuple[str, Any]] = [
    ("say", "打开客厅灯"),
    ("say", "把客厅灯变成蓝色"),
    ("gesture", "grab"),
    ("say", "把它扔到那边"),            # no pointer yet -> should ask for pointing
    ("point", (0.78, 0.72)),            # user points toward the study
    ("say", "把它扔到那边"),            # deictic resolved by pointing
    ("say", "把它扔到厨房"),            # explicit destination
    ("say", "关闭所有灯"),
    ("principal", "guest"),
    ("say", "解锁门锁"),                # guest denied
    ("principal", "local_user"),
    ("say", "解锁门锁"),                # needs confirmation
    ("say", "确认"),
    ("say", "紧急停止"),
    ("say", "打开客厅灯"),              # blocked
    ("say", "解除急停"),
    ("say", "打开客厅灯"),
]


def _print(res: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        print("  -> " + (res.get("reply") or "(无回复)"))
        for a in res.get("actions", []):
            flag = "OK " if a.get("ok") else ("WAIT" if a.get("pending_confirmation") else "ERR")
            print(f"     [{flag}] {a.get('name', a['device'])}: {a['action']} {a.get('params', {})} => {a.get('state', a.get('error', ''))}")


def run_scene_a(rt, as_json: bool = False) -> list[dict[str, Any]]:
    principal = "local_user"
    outs = []
    for kind, val in SCENE_A_SCRIPT:
        if kind == "principal":
            principal = val
            print(f"[切换用户] {principal}")
            continue
        if kind == "say":
            print(f"[{principal}] 说：{val}")
            res = rt.handle_text(val, principal=principal, source="script")
        elif kind == "point":
            print(f"[{principal}] 指向：x={val[0]}, y={val[1]}（模拟手势指向）")
            res = rt.handle_event(Event("pointer.update", "sim-gesture", {"x": val[0], "y": val[1], "source": "sim-hand"}, principal))
        elif kind == "gesture":
            print(f"[{principal}] 手势：{val}")
            res = rt.handle_event(Event("gesture.event", "sim-gesture", {"gesture": val}, principal))
        else:
            continue
        _print(res, as_json)
        outs.append(res)
    print("[最终状态]")
    print(rt._status_text())
    return outs


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="openreality", description="OpenReality Phase 1 prototype")
    p.add_argument("--devices", help="devices JSON config")
    p.add_argument("--policy", help="policy JSON config")
    p.add_argument("--mqtt", action="store_true", help="enable MQTT adapter for devices bound to 'mqtt'")
    p.add_argument("--mqtt-host", default="127.0.0.1")
    p.add_argument("--mqtt-port", type=int, default=1883)
    p.add_argument("--ha-url", help="Home Assistant base URL (token from OPENREALITY_HA_TOKEN)")
    p.add_argument("--audit", help="append audit log (JSONL) to this file")
    p.add_argument("--json", action="store_true", help="print raw JSON results")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("repl", help="interactive text console")
    s = sub.add_parser("say", help="run one or more text commands")
    s.add_argument("text", nargs="+")
    sub.add_parser("demo-scene-a", help="scripted Scene A walkthrough without AR glasses")
    w = sub.add_parser("serve", help="start local web demo (desktop Scene A substitute)")
    w.add_argument("--host", default="127.0.0.1")
    w.add_argument("--port", type=int, default=8765)
    args = p.parse_args(argv)

    rt = build_runtime(args.devices, args.policy, use_mqtt=args.mqtt, mqtt_host=args.mqtt_host,
                       mqtt_port=args.mqtt_port, ha_url=args.ha_url, audit_path=args.audit)

    if args.cmd == "say":
        rc = 0
        for t in args.text:
            print(f"> {t}")
            res = rt.handle_text(t)
            _print(res, args.json)
            rc = rc or (0 if res.get("ok") else 1)
        return rc
    if args.cmd == "demo-scene-a":
        run_scene_a(rt, args.json)
        return 0
    if args.cmd == "repl":
        print("OpenReality Phase 1 文本控制台。输入「帮助」查看示例，Ctrl-D 退出。")
        print("指向模拟：输入 /point x y ；切换用户：/as guest")
        principal = "local_user"
        while True:
            try:
                line = input(f"{principal}> ").strip()
            except EOFError:
                print()
                break
            if not line:
                continue
            if line.startswith("/point"):
                try:
                    _, x, y = line.split()
                    _print(rt.handle_event(Event("pointer.update", "cli", {"x": float(x), "y": float(y), "source": "cli"}, principal)), args.json)
                except ValueError:
                    print("用法：/point 0.8 0.7")
                continue
            if line.startswith("/as"):
                principal = line.split(maxsplit=1)[1].strip()
                continue
            _print(rt.handle_text(line, principal=principal), args.json)
        return 0
    if args.cmd == "serve":
        from .web_server import serve
        serve(rt, args.host, args.port)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())

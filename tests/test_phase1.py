import json
import sys
import threading
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from openreality.app import build_runtime  # noqa: E402
from openreality.adapters import HomeAssistantAdapter, MqttAdapter, MqttClient  # noqa: E402
from openreality.events import Event  # noqa: E402
from openreality.nlu import RuleParser, parse_percent  # noqa: E402
from openreality.registry import Registry  # noqa: E402
from openreality.web_server import make_handler  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402
from fakes import FakeHomeAssistant, FakeMqttBroker  # noqa: E402

DEVICES = ROOT / "configs" / "devices.example.json"


def rt():
    return build_runtime(DEVICES, ROOT / "configs" / "policy.example.json")


def sim(r):
    return r.adapters["simulator"]


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.p = RuleParser(Registry.load(DEVICES))

    def names(self, text):
        return [i.name for i in self.p.parse(text)]

    def test_basic_chinese(self):
        self.assertEqual(self.names("打开客厅灯"), ["light.on"])
        self.assertEqual(self.names("关闭所有灯"), ["light.off"])
        self.assertEqual(self.names("把卧室灯调到百分之三十")[0], "light.brightness")
        self.assertEqual(self.p.parse("把卧室灯调到百分之三十")[0].slots["brightness"], 30)

    def test_multi_clause(self):
        self.assertEqual(self.names("打开卧室的灯，然后关闭客厅灯"), ["light.on", "light.off"])

    def test_orb(self):
        i = self.p.parse("把它扔到那边")[0]
        self.assertEqual(i.name, "orb.transfer")
        self.assertTrue(i.slots.get("dest_deictic"))
        i = self.p.parse("把它扔到厨房")[0]
        self.assertEqual(i.slots.get("dest_room"), "kitchen")

    def test_estop_words(self):
        self.assertEqual(self.names("紧急停止"), ["estop"])
        self.assertEqual(self.names("解除急停"), ["estop_clear"])

    def test_percent(self):
        self.assertEqual(parse_percent("调到 45"), 45)
        self.assertEqual(parse_percent("百分之二十五"), 25)


class OrchestratorTests(unittest.TestCase):
    def test_light_control(self):
        r = rt()
        res = r.handle_text("打开客厅灯")
        self.assertTrue(res["ok"])
        self.assertTrue(sim(r).get_state("light.living_room_main")["on"])
        r.handle_text("把客厅灯变成蓝色")
        self.assertEqual(sim(r).get_state("light.living_room_main")["color"], "blue")
        r.handle_text("关闭所有灯")
        self.assertFalse(any(sim(r).get_state(d.id)["on"] for d in r.registry.all_lights()))

    def test_scene_a_deictic_requires_pointer(self):
        r = rt()
        r.handle_text("打开客厅灯")
        res = r.handle_text("把它扔到那边")
        self.assertFalse(res["ok"])
        r.handle_event(Event("pointer.update", "test", {"x": 0.78, "y": 0.72, "source": "sim-hand"}))
        res = r.handle_text("把它扔到那边")
        self.assertTrue(res["ok"], res)
        self.assertEqual(r.ctx.orb_holder, "light.study_desk")
        self.assertFalse(sim(r).get_state("light.living_room_main")["on"])
        self.assertTrue(sim(r).get_state("light.study_desk")["on"])
        self.assertEqual(res["effects"][0]["type"], "orb.transfer")

    def test_scene_a_stale_pointer_rejected(self):
        r = rt()
        r.ctx.pointer_ttl_s = 0.01
        r.handle_event(Event("pointer.update", "test", {"x": 0.78, "y": 0.72}))
        time.sleep(0.05)
        self.assertFalse(r.handle_text("把它扔到那边")["ok"])

    def test_scene_a_named_room_carries_color(self):
        r = rt()
        r.handle_text("打开客厅灯")
        r.handle_text("把它变成蓝色")
        res = r.handle_text("把它扔到书房")   # study lamp has no color capability
        self.assertTrue(res["ok"])
        res = r.handle_text("把它扔到厨房")
        self.assertEqual(sim(r).get_state("light.kitchen_strip")["color"], "blue")

    def test_guest_permission_denied(self):
        r = rt()
        res = r.handle_text("解锁门锁", principal="guest")
        self.assertFalse(res["ok"])
        self.assertTrue(sim(r).get_state("lock.front_door")["locked"])
        self.assertTrue(r.handle_text("打开客厅灯", principal="guest")["ok"])

    def test_critical_requires_confirmation(self):
        r = rt()
        r.handle_text("解锁门锁")
        self.assertTrue(sim(r).get_state("lock.front_door")["locked"])
        r.handle_text("确认")
        self.assertFalse(sim(r).get_state("lock.front_door")["locked"])

    def test_cancel_confirmation(self):
        r = rt()
        r.handle_text("解锁门锁")
        r.handle_text("取消")
        r.handle_text("确认")
        self.assertTrue(sim(r).get_state("lock.front_door")["locked"])

    def test_estop(self):
        r = rt()
        r.handle_text("紧急停止")
        res = r.handle_text("打开客厅灯")
        self.assertFalse(res["ok"])
        self.assertFalse(sim(r).get_state("light.living_room_main")["on"])
        r.handle_text("解除急停")
        self.assertTrue(r.handle_text("打开客厅灯")["ok"])

    def test_unknown_principal_denied(self):
        r = rt()
        self.assertFalse(r.handle_text("打开客厅灯", principal="stranger")["ok"])


class AdapterTests(unittest.TestCase):
    def test_mqtt_adapter_publishes(self):
        broker = FakeMqttBroker()
        try:
            cfg = json.loads(DEVICES.read_text(encoding="utf-8"))
            for d in cfg["devices"]:
                if d["id"] == "light.living_room_main":
                    d["binding"] = {"adapter": "mqtt", "ref": "living_room_main"}
            tmp = ROOT / "tests" / "_tmp_devices_mqtt.json"
            tmp.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
            r = build_runtime(tmp, ROOT / "configs" / "policy.example.json")
            r.adapters["mqtt"] = MqttAdapter(MqttClient("127.0.0.1", broker.port))
            res = r.handle_text("打开客厅灯")
            self.assertTrue(res["ok"], res)
            r.handle_text("把客厅灯调到 50%")
            time.sleep(0.2)
            self.assertEqual(broker.connects, 1)
            self.assertEqual(broker.published[0][0], "openreality/living_room_main/set")
            self.assertEqual(json.loads(broker.published[0][1])["state"], "ON")
            self.assertEqual(json.loads(broker.published[1][1])["brightness"], 128)
        finally:
            broker.close()
            tmp.unlink(missing_ok=True)

    def test_home_assistant_adapter(self):
        ha = FakeHomeAssistant()
        try:
            cfg = json.loads(DEVICES.read_text(encoding="utf-8"))
            for d in cfg["devices"]:
                if d["id"] == "light.bedroom_main":
                    d["binding"] = {"adapter": "homeassistant", "ref": "light.bedroom"}
            tmp = ROOT / "tests" / "_tmp_devices_ha.json"
            tmp.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
            r = build_runtime(tmp, ROOT / "configs" / "policy.example.json")
            r.adapters["homeassistant"] = HomeAssistantAdapter(ha.url, "test-token")
            self.assertTrue(r.handle_text("打开卧室灯")["ok"])
            self.assertTrue(r.handle_text("把卧室灯调到 40%")["ok"])
            self.assertEqual(ha.calls[0][0], "/api/services/light/turn_on")
            self.assertEqual(ha.calls[0][1]["entity_id"], "light.bedroom")
            self.assertEqual(ha.calls[1][1]["brightness_pct"], 40)
            # wrong token -> action reported as failed, no crash
            r.adapters["homeassistant"] = HomeAssistantAdapter(ha.url, "wrong")
            res = r.handle_text("关闭卧室灯")
            self.assertFalse(res["ok"])
        finally:
            ha.close()
            tmp.unlink(missing_ok=True)


class WebTests(unittest.TestCase):
    def test_web_api(self):
        r = rt()
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(r))
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{port}"
        try:
            html = urllib.request.urlopen(base + "/").read().decode()
            self.assertIn("OpenReality", html)
            state = json.loads(urllib.request.urlopen(base + "/api/state").read())
            self.assertEqual(len(state["devices"]), 6)

            def post(path, obj):
                req = urllib.request.Request(base + path, data=json.dumps(obj).encode(), method="POST",
                                             headers={"Content-Type": "application/json"})
                return json.loads(urllib.request.urlopen(req).read())

            self.assertTrue(post("/api/command", {"text": "打开客厅灯"})["ok"])
            post("/api/event", {"type": "gesture.event", "payload": {"gesture": "grab"}})
            post("/api/event", {"type": "pointer.update", "payload": {"x": 0.75, "y": 0.25, "source": "mouse"}})
            res = post("/api/command", {"text": "把它扔到那边"})
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["state"]["context"]["orb_holder"], "light.bedroom_main")
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()

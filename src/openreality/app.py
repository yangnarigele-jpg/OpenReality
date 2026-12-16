"""Wiring: build a runtime from config files."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .adapters import HomeAssistantAdapter, MqttAdapter, MqttClient, SimulatorAdapter
from .orchestrator import Orchestrator
from .registry import Registry
from .safety import SafetyGate

REPO_ROOT = Path(__file__).resolve().parents[2]


def default_config(name: str) -> Path:
    env = os.environ.get("OPENREALITY_" + name.upper())
    if env:
        return Path(env)
    cwd = Path.cwd() / "configs" / name
    if cwd.exists():
        return cwd
    return REPO_ROOT / "configs" / name


def build_runtime(devices: str | Path | None = None, policy: str | Path | None = None, *, use_mqtt: bool = False,
                  mqtt_host: str = "127.0.0.1", mqtt_port: int = 1883, ha_url: str | None = None,
                  audit_path: str | Path | None = None) -> Orchestrator:
    registry = Registry.load(devices or default_config("devices.example.json"))
    safety = SafetyGate.load(policy or default_config("policy.example.json"), audit_path)
    adapters: dict[str, Any] = {"simulator": SimulatorAdapter()}
    if use_mqtt:
        adapters["mqtt"] = MqttAdapter(MqttClient(mqtt_host, mqtt_port))
    ha_url = ha_url or os.environ.get("OPENREALITY_HA_URL")
    token = os.environ.get("OPENREALITY_HA_TOKEN")
    if ha_url and token:
        adapters["homeassistant"] = HomeAssistantAdapter(ha_url, token)
    return Orchestrator(registry, adapters, safety)

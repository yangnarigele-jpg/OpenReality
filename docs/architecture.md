# OpenReality 架构与模块接口

> 详细论证见 [project-kickoff.md](project-kickoff.md) 第 6、7 节。本文是面向贡献者的接口说明。

## 1. 分层

```
USER
 ↓
终端层 Terminals          AR 眼镜 / 电脑摄像头+屏幕 / 手机 / 语音卫星 / ESP32 CSI 节点
 ↓  统一事件（schemas/event.schema.json）
交互层 Interaction Layer  Voice · Gesture · Pointing/Gaze · Spatial Perception
 ↓
AI 编排引擎 Orchestrator  意图解析 → 指代/目标解析（多模态融合）→ 动作计划 → 反馈生成
 ↓
安全与隐私门 Safety Gate  权限 · 关键操作确认 · 紧急停止 · 审计 · 感知授权
 ↓
环境引擎 Environment      Device Integration（HA/MQTT 适配器）· Spatial Mapping · Wi-Fi Sensing 状态
 ↓
REAL WORLD               智能灯光 · 智能家居 · 音频设备 · 电脑
```

与任务书参考结构的差异只有一处：把「安全与隐私门」显式放在编排引擎与设备之间，保证**任何**来源的动作都必须经过它。

## 2. 模块接口（Phase 1 已实现的部分标注 ✅）

### 2.1 事件 `Event` ✅

```python
Event(type, source, payload, principal="local_user", ts, id, confidence=1.0)
```

| type | payload 示例 | 产生者 |
| --- | --- | --- |
| `text.command` ✅ | `{"text": "把它扔到那边"}` | CLI、网页 |
| `voice.final` ✅（接口） | `{"text": "..."}` | 语音识别模块（Phase 1 后续接入） |
| `pointer.update` ✅ | `{"x": 0.78, "y": 0.72, "source": "webcam-hand"}` | 鼠标、手部指向、视线 |
| `gesture.event` ✅ | `{"gesture": "grab" \| "release"}` | 手势识别 |
| `presence.update` | `{"room": "living_room", "present": true}` | Wi-Fi CSI（Phase 3） |

### 2.2 意图解析 `RuleParser.parse(text) -> list[Intent]` ✅

`Intent(name, slots, raw)`。后续 LLM 规划器实现相同签名即可替换或并联。

### 2.3 交互上下文 `InteractionContext` ✅

保存最近一次指向（带有效期，默认 8 秒）、光球所在设备、抓取状态、光球颜色。用于解析「它」「那边」等指示表达。

### 2.4 设备适配器 `DeviceAdapter` ✅

```python
class DeviceAdapter(Protocol):
    name: str
    def apply(self, ref: str, action: str, params: dict) -> dict: ...
    def get_state(self, ref: str) -> dict: ...
    def close(self) -> None: ...
```

已实现：`SimulatorAdapter`、`MqttAdapter`（标准库 MQTT 3.1.1 发布）、`HomeAssistantAdapter`（REST）。

### 2.5 安全门 `SafetyGate` ✅

- `check_device(principal, device, action)`：按 `configs/policy.example.json` 判断权限；
- `needs_confirmation(device)`：`critical: true` 的设备需确认；
- `estop()` / `clear_estop()`；
- `log()`：审计记录。

### 2.6 设备登记 `Registry` ✅

`configs/devices.example.json`：房间别名、设备别名、能力、位置（归一化坐标）、适配器绑定。Phase 4 将位置扩展为三维空间锚点。

## 3. 网页演示 API ✅

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 桌面演示页面 |
| GET | `/api/state` | 设备、上下文、急停状态 |
| POST | `/api/command` | `{"text": "...", "principal": "local_user"}` |
| POST | `/api/event` | 规范化事件 |

默认只监听 `127.0.0.1`。

## 4. 演进方向

- Phase 1 后续：进程内调用改为本地事件总线（WebSocket/MQTT），接入本地流式 ASR。
- Phase 2：手势模块输出 `gesture.event` 与 `pointer.update`。
- Phase 3：CSI 节点通过 MQTT 输出 `presence.update`，需授权开关。
- Phase 4：AR 客户端订阅状态并渲染锚定的虚拟光球，上报手势/视线事件。
- Phase 5：稳定事件与适配器协议，发布 SDK。

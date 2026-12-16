# 开发文档

## 环境

- Python 3.11+（开发验证环境为 Python 3.13.5，Linux）。
- Phase 1 骨架只使用标准库，无需安装依赖。
- 可选：`pip install -e .` 安装 `openreality` 命令；`pip install -e ".[dev]"` 安装 pytest。

## 常用命令

| 命令 | 作用 |
| --- | --- |
| `PYTHONPATH=src python3 -m openreality demo-scene-a` | 脚本化场景 A 演示（含权限、确认、急停） |
| `PYTHONPATH=src python3 -m openreality repl` | 交互式文本控制台；`/point x y` 模拟指向，`/as guest` 切换身份 |
| `PYTHONPATH=src python3 -m openreality say "..."` | 执行一条或多条指令 |
| `PYTHONPATH=src python3 -m openreality serve --port 8765` | 桌面网页演示 |
| `python3 -m unittest discover -s tests -v` | 运行测试 |

通用参数：`--devices`、`--policy`、`--mqtt`、`--mqtt-host`、`--mqtt-port`、`--ha-url`、`--audit <file.jsonl>`、`--json`。

## 代码导览

1. `cli.py` / `web_server.py` 接收输入，构造 `Event`。
2. `orchestrator.py` 调用 `nlu.RuleParser` 得到意图列表（按逗号、「然后」等拆分多指令）。
3. 目标解析：设备别名 > 房间 > 「所有」> 上一次操作的灯。
4. 场景 A：`orb.transfer` 的目标可以是设备名、房间名，或指示代词「那边」。指示代词必须结合**有效期内**的指向，选择离指向点最近、且不是当前光球所在的灯。
5. 每个设备动作先经 `safety.SafetyGate` 检查权限与确认要求，再由 `binding.adapter` 指定的适配器执行。
6. 返回结构化结果：`reply`（给用户的话）、`actions`（设备动作）、`effects`（给显示端的动画提示，如 `orb.transfer`）。

## 添加一个新设备

编辑设备配置（或复制 `configs/devices.example.json`）：

```json
{
  "id": "light.desk_lamp", "name": "书桌灯", "room": "study", "kind": "light",
  "aliases": ["书桌灯"], "capabilities": ["on_off", "brightness"], "critical": false,
  "position": {"x": 0.8, "y": 0.8},
  "binding": {"adapter": "homeassistant", "ref": "light.desk_lamp"}
}
```

## 添加一个新适配器

在 `src/openreality/adapters/` 新建类，实现 `apply/get_state/close`，在 `app.build_runtime` 中注册，并在 `tests/` 中用本地模拟服务验证。

## 添加新的意图

在 `nlu.py` 的 `_parse_clause` 中添加规则，在 `orchestrator.py` 中添加处理分支，并补充测试。涉及物理动作时必须走 `_execute_checked`。

## 桌面演示中的场景 A 替代路径

没有 AR 眼镜时：

1. 屏幕上的俯视平面图代替 AR 叠加，光球画在当前所属灯的位置；
2. 鼠标移动或电脑摄像头的食指位置作为「指向」；
3. 点击光球、捏合手势或说「抓起光球」表示抓取；
4. 输入或说出「把它扔到那边」，系统用最近的指向解析目标，并让光球动画飞向目标灯，同时切换模拟灯光状态。

网页中的摄像头手势使用 MediaPipe Tasks Vision（从 CDN 加载，需要联网）；浏览器语音识别（Web Speech API）是否经过云端取决于浏览器，**不属于本地优先路径**，仅用于演示。正式的本地语音输入应接入 sherpa-onnx / FunASR 等本地模型（见任务列表）。

## 测试策略

- 解析器、编排、安全规则：纯单元测试。
- MQTT / Home Assistant 适配器：`tests/fakes.py` 提供本地模拟 broker 与 HA REST 服务。
- 网页 API：启动临时 HTTP 服务器并通过 HTTP 调用。
- 真实硬件测试由社区实现者在自己的环境中完成，并按 Issue 模板提交实验报告。

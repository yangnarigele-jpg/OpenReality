# OpenReality — 开源空间交互系统

> **The World Is The Interface.** 现实世界，就是新的交互界面。

OpenReality 是一个完全开源的空间交互系统构想与实现项目：让人通过**自然语言、手势和空间感知**理解并操作周围的现实设备（智能灯光、音响、家电、电脑），最终以 AR 智能眼镜作为主要交互终端，整合语音、手势、Wi-Fi 感知（CSI）、AI 编排与智能家居。

本仓库是**给开发者和社区的起点**。项目发起人只提供愿景与方向，不采购硬件；实现、实验和演示由有能力的开发者与社区共同完成。

- 许可证：Apache-2.0（见 [LICENSE](LICENSE)）
- 当前状态：**Phase 1 骨架**，可在没有硬件的情况下运行（模拟设备），可对接 Home Assistant REST API 与 MQTT。
- 完整调研、可行性、架构与路线：[docs/project-kickoff.md](docs/project-kickoff.md)

## 核心场景

| 场景 | 描述 | 对应阶段 |
| --- | --- | --- |
| A（重点展示） | AR 显示虚拟光球 → 手势抓取 → 说「把它扔到那边」→ AI 结合手势、语音与指向判断目标 → 光效从一处灯光转移到另一处 | Phase 1 起步（文本/指向替代），Phase 2 手势，Phase 4 AR |
| B | 无接触控制：抬手调灯、指向设备、手势调音量、语音+动作组合控制多设备 | Phase 2 |
| C | 进入房间后，Wi-Fi 感知人体存在与活动，授权后反馈 | Phase 3 |

## 快速开始（无需任何硬件）

要求：Python 3.11 或更高版本。Phase 1 骨架**没有第三方依赖**。

```bash
git clone <仓库地址> openreality && cd openreality

# 1) 脚本化的场景 A 演示（文本 + 模拟指向）
PYTHONPATH=src python3 -m openreality demo-scene-a

# 2) 交互式文本控制台
PYTHONPATH=src python3 -m openreality repl

# 3) 单条指令
PYTHONPATH=src python3 -m openreality say "打开客厅灯" "把它扔到卧室"

# 4) 桌面网页演示：屏幕俯视图 + 鼠标/摄像头手势 代替 AR 光球
PYTHONPATH=src python3 -m openreality serve --port 8765
# 浏览器打开 http://127.0.0.1:8765/
```

也可以安装后直接使用命令：`pip install -e . && openreality demo-scene-a`

运行测试：

```bash
python3 -m unittest discover -s tests -v
```

### 示例指令

```
打开客厅灯            关闭所有灯            把卧室灯调到百分之三十
客厅灯调亮一点        把厨房灯带变成蓝色     打开卧室的灯，然后关闭客厅灯
抓起光球              把它扔到那边（需先指向） 把它扔到厨房
把音量调到 20         声音小一点
解锁门锁 → 确认       紧急停止 / 解除急停     状态 / 帮助
turn on kitchen light
```

### 连接真实设备（可选，由实现者准备）

- **Home Assistant**：设置环境变量 `OPENREALITY_HA_URL`（如 `http://homeassistant.local:8123`）和 `OPENREALITY_HA_TOKEN`（长期访问令牌），并把设备配置中的 `binding` 改为 `{"adapter": "homeassistant", "ref": "light.xxx"}`。
- **MQTT**：加 `--mqtt --mqtt-host <broker>`，并把设备 `binding` 改为 `{"adapter": "mqtt", "ref": "<topic 名>"}`，默认发布到 `openreality/<ref>/set`。

> 注意：Home Assistant 与 MQTT 适配器目前只通过**本地模拟的 HA/MQTT 服务**做过自动化测试，尚未在真实 Home Assistant 或真实灯具上验证。

## 仓库结构

```
openreality/
├── README.md                 本文件
├── LICENSE                   Apache-2.0
├── CONTRIBUTING.md           贡献指南
├── CODE_OF_CONDUCT.md        行为准则
├── SECURITY.md               安全与隐私政策
├── pyproject.toml            Python 包定义
├── configs/                  设备登记表与安全策略示例
├── schemas/                  事件与设备 JSON Schema（草案）
├── src/openreality/          Phase 1 骨架源码
│   ├── nlu.py                规则式中英文意图解析
│   ├── orchestrator.py       编排引擎：意图→目标解析→计划→安全检查→适配器
│   ├── context.py            指向/抓取等短期交互上下文（多模态融合）
│   ├── safety.py             权限、关键操作确认、紧急停止、审计
│   ├── registry.py           厂商无关的设备/房间登记
│   ├── adapters/             simulator / mqtt / homeassistant
│   ├── web_server.py, web/   桌面网页演示（场景 A 替代路径）
│   └── cli.py                命令行入口
├── tests/                    单元与集成测试（含本地模拟 MQTT broker / HA 服务）
├── examples/                 示例会话
├── firmware/esp32-csi/       Phase 3 预留
├── hardware/                 社区硬件验证记录
└── docs/                     项目启动文档、开发文档、路线图、任务列表
```

## 文档

- [docs/project-kickoff.md](docs/project-kickoff.md)：12 项启动研究（调研、可行性、硬件参考、架构、技术栈、MVP、成本风险、创新点、社区协作）
- [docs/development.md](docs/development.md)：开发文档
- [docs/architecture.md](docs/architecture.md)：架构与模块接口
- [docs/roadmap.md](docs/roadmap.md)：分阶段路线图
- [docs/tasks.md](docs/tasks.md)：初期任务列表

## 隐私与安全

本地优先、尽量减少云端传输；未经授权不采集人体活动信息；设备操作有权限管理；重要物理操作需要确认；提供紧急停止。详见 [SECURITY.md](SECURITY.md)。

## 参与

请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。欢迎认领 [docs/tasks.md](docs/tasks.md) 中的任务。

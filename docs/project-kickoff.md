# OpenReality 项目启动文档

**OpenReality — Open-Source Spatial Interaction System**
**The World Is The Interface. 现实世界，就是新的交互界面。**

- 文档日期：2026-12-16（北京时间）
- 面向读者：愿意接手实现的全球开发者、研究者与开源社区
- 项目定位：完全开源（建议 Apache-2.0），不绑定单一厂商
- 关于硬件：项目发起人只提供想法与方向，不采购硬件，也没有技术和资金去采购。本文第 5 节的硬件方案与价格是**给社区实现者的参考**，不是要求任何人购买。

---

## 0. 摘要

1. **构想成立，但需要拆解。** 语音控制智能家居、摄像头手部追踪、ESP32 Wi-Fi CSI 存在/运动检测都已有成熟或可用的开源实现；真正困难的是把它们**实时、可靠、跨环境地融合**，以及 AR 眼镜端的开放接入。
2. **场景 A 可以分阶段实现。** 「抓取光球 + 说『把它扔到那边』+ 灯光转移」在桌面替代方案（电脑摄像头/屏幕）上就可以先做出来；本仓库已提供一个可运行的 Phase 1 骨架，实现了文本指令、指向解析、灯光转移、权限、确认与急停。
3. **Wi-Fi CSI 适合做「存在/运动」这类粗粒度感知，不适合作为精细手势或姿态输入的主力。** 早期 WiSee/WiTrack 依赖专用或改装硬件；普通 ESP32 的 CSI 在跨房间、跨环境时泛化能力有限。
4. **AR 眼镜放在后期**：价格高、SDK 开放程度不一、形态和平台变化快，而场景 A 的核心交互逻辑可以先在电脑上验证。
5. **推进方式**：以开源社区协作推进，按 Phase 1→5 分阶段交付可演示成果，用清晰的任务列表、贡献指南和实验报告吸引开发者。

> 标注约定：
> - **【来源】** 有论文、官方文档或项目页面支持，附链接；
> - **【推断】** 基于已有资料的工程判断，尚未实测；
> - **【估算】** 成本或时间的粗略估计。
>
> 价格均为 2026-12-16 检索到的公开页面标价（美元，未含税运），会随时间和地区变化。

---

## 1. 全球相关论文、专利和开源项目调研

### 1.1 语音与实时交互

| 项目/技术 | 说明 | 来源 |
| --- | --- | --- |
| Home Assistant Assist + Wyoming 协议 | 本地语音流水线：唤醒词 → 语音识别（Whisper 等）→ 意图 → 语音合成（Piper）；Wyoming 协议连接外部语音服务 | 【来源】https://www.home-assistant.io/integrations/wyoming/ |
| Home Assistant LLM 集成 / MCP | HA 提供 LLM 工具接口；内置 MCP Server 集成，允许 AI 应用读取状态、控制设备 | 【来源】https://www.home-assistant.io/integrations/llm/ ，https://www.home-assistant.io/integrations/mcp_server/ |
| sherpa-onnx | 本地离线语音识别（支持流式 Zipformer，含中英模型）、语音合成、关键词检测，基于 ONNX Runtime | 【来源】https://github.com/k2-fsa/sherpa-onnx ，https://k2-fsa.github.io/sherpa/onnx/ |
| FunASR | 开源语音识别工具包，提供 Paraformer、SenseVoice 等中文模型，支持流式识别与 VAD | 【来源】https://github.com/modelscope/FunASR |
| OpenAI Realtime API | 云端实时语音对话接口；官方价格页显示 GPT-Live 按分钟计费（活跃 $0.05/分钟） | 【来源】https://developers.openai.com/api/docs/pricing |
| Ollama 工具调用 | 本地大模型可通过工具调用执行动作 | 【来源】https://docs.ollama.com/capabilities/tool-calling |
| Home Assistant Voice Preview Edition | Nabu Casa 官方语音卫星，ESP32-S3，本地唤醒词，带硬件麦克风静音开关 | 【来源】https://www.home-assistant.io/blog/2024/12/19/voice-preview-edition-the-era-of-open-voice/ |

### 1.2 手势与多模态交互

| 项目/技术 | 说明 | 来源 |
| --- | --- | --- |
| 「Put-That-There」（Bolt, 1980, MIT） | 用语音 + 指向把图形放到指定位置，是「把它放到那边」这类语音+指向交互的经典原型 | 【来源】https://www.media.mit.edu/publications/put-that-there-voice-and-gesture-at-the-graphics-interface/ |
| MediaPipe Hand Landmarker | 检测手部 21 个关键点，支持 Web、Android、iOS、Python | 【来源】https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker |
| MediaPipe Gesture Recognizer | 在关键点基础上识别预定义手势 | 【来源】https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/web/vision/README.md |

### 1.3 Wi-Fi 感知（CSI）

| 项目/论文 | 说明 | 来源 |
| --- | --- | --- |
| WiSee（MobiCom 2013） | 利用无线信号做全屋手势识别，使用改装/专用接收设备提取多普勒变化 | 【来源】https://wisee.cs.washington.edu/ ，https://dl.acm.org/doi/10.1145/2500423.2500436 |
| WiTrack（NSDI 2014，MIT） | 使用 FMCW 无线电做三维人体追踪，不是普通 Wi-Fi 网卡 | 【推断：基于对该论文的既有了解，本次未重新打开原文】 |
| IEEE 802.11bf-2025 | WLAN 感知标准修订，2025-05-28 获批，2025-09-26 发布，定义感知测量的建立与交换方式 | 【来源】https://ieeexplore.ieee.org/document/10945622 ，标准文本 https://people.freebsd.org/~adrian/net80211/80211bf-2025.pdf |
| Espressif esp-csi | 官方 CSI 示例，全系 ESP32 支持 CSI；厂商给出的 CSI 性能排序：ESP32-C5 > ESP32-C6 > ESP32-C3 ≈ ESP32-S3 > ESP32；esp-radar / esp_wifi_sensing 提供人体活动检测 | 【来源】https://github.com/espressif/esp-csi ，https://docs.espressif.com/projects/esp-techpedia/en/latest/esp-friends/solution-introduction/esp-csi/esp-csi-solution.html |
| ESPectre | ESP32 CSI 运动检测，支持 ESPHome、MQTT、Matter，本地运行；**GPLv3** | 【来源】https://github.com/francescopace/espectre |
| esphome-wifi-csi（ESPectre 分支） | 增加呼吸率、多节点感知等，实验性支持 ESP32-C5 5 GHz | 【来源】https://github.com/PeterkoCZ91/esphome-wifi-csi |
| Person-in-WiFi 3D（TPAMI） | 用 Wi-Fi 做三维人体感知的研究模型 | 【来源】https://www.computer.org/csdl/journal/tp/5555/01/11556388/2hbkFLqbBIs |
| RePos（arXiv 2026） | 研究跨环境 Wi-Fi 三维姿态估计，侧面说明跨环境泛化仍是研究难点 | 【来源】https://arxiv.org/html/2607.02986v1 |
| RuView（原 wifi-densepose） | 宣称用 ESP32 CSI 做存在、呼吸、姿态等；媒体报道其撤回过「100% 存在检测」的说法，项目自己也发布了回应 | 【来源】https://github.com/ruvnet/wifi-densepose ，https://lockergnome.com/ruview-esp32-wifi-reflections-room-sensor/ 。**结论：其高级能力需社区自行复现验证，不应直接当作已实现能力。** |

### 1.4 AR / XR

| 设备/平台 | 说明 | 来源 |
| --- | --- | --- |
| XREAL AURA（Android XR） | 2026-10-28 发布的 Android XR 眼镜，支持手势追踪；美国售价约 $1,099（含限时优惠信息） | 【来源】https://9to5google.com/2026/10/28/xreal-aura-is-coming-in-november-with-a-special-200-off-launch-discount/ ，https://us.shop.xreal.com/blogs/guides/xreal-aura-first-setup-connections-fit-and-hand-tracking |
| Meta Quest 3 | 透视混合现实头显，支持 WebXR 与手部追踪；美国官方价 $599.99（512GB） | 【来源】https://www.meta.com/quest/quest-3/ ，https://www.meta.com/blog/update-meta-quest-pricing/ |
| Meta Ray-Ban Display | 单目显示眼镜，配合 Neural Band 肌电手环做手势输入；约 $799（含手环） | 【来源】https://buildforglasses.com/devices/meta-ray-ban-display/ |
| Even Realities G2 | 双目单色 micro-LED 显示眼镜，无摄像头；2026-11 发布面向企业的 SDK，需按设备序列号授权 | 【来源】https://hub.evenrealities.com/docs ，https://www.evenrealities.com/blogs/news/introducing-the-even-g2-enterprise-sdk |

### 1.5 智能家居

| 项目 | 说明 | 来源 |
| --- | --- | --- |
| Home Assistant REST API / WebSocket API | REST 用于调用服务；WebSocket 是主要 API，可订阅状态变化 | 【来源】https://www.home-assistant.io/developers/rest_api/ ，https://www.home-assistant.io/developers/websocket_api/ |
| Home Assistant Matter 集成 | 支持 Matter 设备 | 【来源】https://www.home-assistant.io/integrations/matter/ |
| WLED | ESP8266/ESP32 上的开源可寻址灯带固件，Home Assistant 有集成；适合场景 A 的「光效移动」 | 【来源】https://www.home-assistant.io/integrations/wled/ |
| MQTT | 轻量发布/订阅协议，ESP32、ESPHome、HA 普遍支持 | 【推断：通用常识，未单独引用规范】 |

### 1.6 专利（初步检索，不构成法律意见）

| 专利/申请 | 相关内容 | 来源 |
| --- | --- | --- |
| US 2021/0406529 A1 | 在人工现实环境中基于手势投放和操控虚拟内容 | 【来源】https://patents.justia.com/patent/20210406529 |
| US 11,644,902 B2 | 基于注视与手势在头戴设备与其他设备间转移内容 | 【来源】https://patents.google.com/patent/US11644902B2 |
| US 2026/0029858 A1 | AR 眼镜作为 IoT 遥控器 | 【来源】https://patents.justia.com/patent/20260029858 |
| US 12,386,416 B2 / EP 4 241 156 A1 | 用混合/虚拟/增强现实控制次级设备；提到可生成虚拟球并关联到实体（如灯） | 【来源】https://patents.google.com/patent/US12386416B2 ，https://patents.google.com/patent/EP4241156A1 |

**含义**：AR 中操控虚拟物体、用 AR 控制 IoT 设备等方向已有专利布局。开源项目以 Apache-2.0 发布不等于自动获得专利自由；Apache-2.0 的专利授权只覆盖贡献者自身的专利。社区若计划商业化衍生产品，应另行做专利自由实施（FTO）检索。【推断】

---

## 2. 现有技术已经实现了哪些功能

| 能力 | 现状判断 | 依据 |
| --- | --- | --- |
| 本地语音识别与智能家居语音控制 | **已实现且成熟**：HA Assist + Whisper/Piper，本地流式 ASR 工具齐全 | 【来源】1.1 节 |
| 自然语言理解复杂指令、多设备控制 | **部分实现**：HA 内置意图 + LLM 工具调用可用，但复杂指代（「它」「那边」）需要额外上下文 | 【来源】HA LLM 集成；【推断】指代部分 |
| 实时语音对话 | **已实现**，云端方案成熟（需联网、有费用），本地全双工方案仍在发展 | 【来源】OpenAI 价格页 |
| 摄像头手部关键点与手势识别 | **已实现且成熟**（MediaPipe），在普通电脑/手机上可实时运行 | 【来源】MediaPipe 文档 |
| 语音 + 指向的多模态交互 | **概念早已实现**（1980 Put-That-There），但与智能家居、AR 的开放整合较少 | 【来源】MIT 页面 |
| Wi-Fi CSI 存在/运动检测 | **可用**：ESP32 + esp-csi / ESPectre 可做本地运动与存在检测 | 【来源】esp-csi、ESPectre |
| Wi-Fi CSI 活动识别、轨迹、姿态 | **研究阶段**：论文中有结果，但依赖特定环境、设备和训练数据，跨环境泛化仍是研究问题 | 【来源】Person-in-WiFi 3D、RePos；【推断】工程可用性 |
| Wi-Fi 手势识别 | **研究演示**：WiSee 等展示过，但依赖专用/改装硬件，普通 ESP32 上不可直接复用 | 【来源】WiSee；【推断】ESP32 可复用性 |
| AR 显示与空间定位 | **已实现于商业设备**：XR 头显/眼镜具备透视、手势、空间定位能力，但价格高、开放性不一 | 【来源】1.4 节 |
| 智能灯光与设备联动 | **已实现且成熟**：HA、MQTT、Matter、WLED | 【来源】1.5 节 |
| 「光球抓取 → 扔到那边 → 灯光转移」完整闭环 | **未发现现成的开源实现**；各组成部分分别存在，专利中有相近思路 | 【推断】基于本次检索，不能排除存在未检索到的项目 |

---

## 3. 技术之间的主要断层

1. **多模态指代解析缺失**：语音系统通常不懂「那边」，手势系统通常不懂「扔」。需要一个共享的时空上下文，把指示词与最近的指向/视线/抓取状态对应起来。（本仓库骨架用简化规则实现了这一点。）【推断】
2. **统一事件与时间对齐缺失**：语音、手势、CSI 各自有时钟、频率和延迟，缺少开放的统一事件格式与时间同步约定。【推断】
3. **空间坐标系不统一**：AR 的空间锚点、摄像头图像坐标、CSI 的「房间级」存在信息、智能灯的「实体 ID」之间没有通用映射。【推断】
4. **CSI 能力与交互需求不匹配**：CSI 在普通硬件上较可靠的是存在/运动，而交互需要的是精细指向和手势；把 CSI 当作手势输入会带来误触发。【来源】esp-csi 定位为人体检测/室内定位；【推断】
5. **AR 终端开放性不一**：有的眼镜 SDK 面向企业授权，有的生态封闭；开源项目难以保证长期、自由地接入某一款眼镜。【来源】Even G2 企业 SDK；【推断】其他设备
6. **安全边界缺少统一层**：LLM 可以直接调用 HA 工具（MCP），但权限、确认、急停需要在设备动作之前统一执行。【来源】HA MCP；【推断】
7. **隐私与感知授权缺少标准做法**：Wi-Fi 感知可以在人不察觉时判断存在与活动，需要默认关闭与明确授权。【来源】802.11bf 相关隐私讨论见检索结果；【推断】
8. **许可证差异**：部分优秀 CSI 项目为 GPLv3，与 Apache-2.0 主体需要保持边界。【来源】ESPectre

---

## 4. 整个构想的技术可行性评估

| 模块 | 可行性结论 | 主要限制 |
| --- | --- | --- |
| 语音交互 | **高** | 中文远场识别受麦克风与噪声影响；本地模型需要一定算力；云端方案违背「尽量减少云端」原则 |
| 智能灯光/家居控制 | **高** | 不同品牌协议差异由 HA 屏蔽；灯泡状态切换有网络延迟；部分灯不支持颜色 |
| 手势识别（摄像头） | **中高** | 需要摄像头看到手；光照、遮挡、视野限制；AR 眼镜上的手势能力取决于设备 |
| 多模态融合（场景 A） | **中高** | 指代解析规则可行；难点是指向精度、时间对齐和误触发；需要用户研究确定自然的交互方式 |
| Wi-Fi CSI 感知（场景 C） | **中**（存在/运动）；**低到中**（活动识别）；**低**（普通硬件上的精细轨迹/姿态） | 环境变化、多人、穿墙干扰、需要现场校准；原始 CSI 本身也是敏感数据 |
| AR 集成（场景 A 完整形态） | **中** | 设备昂贵；SDK 开放程度与许可；空间锚定精度；佩戴舒适度 |
| 隐私与安全机制 | **高** | 需要在架构上强制执行，而不是依赖各模块自觉 |
| 开放生态 | **中高** | 取决于社区规模、维护者投入与文档质量 |

**总体结论**：作为分阶段的开源研究与原型项目，**整体可行**。Phase 1–2（语音 + 灯光 + 摄像头手势 + 桌面版场景 A）可行性高；Phase 3 可实现授权后的存在/运动感知，但不应承诺精细姿态；Phase 4 取决于可获得且开放的 XR 设备。完整愿景「AR 眼镜 + 语音 + 手势 + 空间感知 + 现实反馈」的自然连续体验属于**需要长期迭代的目标**，而不是短期可交付的成品。【推断】

### 场景逐项判断

- **场景 A**：可行。无 AR 时用屏幕显示光球、摄像头或鼠标提供抓取与指向；有 XR 设备后再迁移到 AR。灯光转移用可寻址灯带（WLED）效果最直观，用多盏灯则表现为「这边灭、那边亮」。【推断】
- **场景 B**：可行，摄像头手势 + 语音即可；「指向某个设备」需要设备在空间中的位置信息或视觉识别。【推断】
- **场景 C**：存在/运动检测可行；活动识别需按环境训练并实测；必须默认关闭并在授权后启用。【来源】esp-csi、ESPectre；【推断】

---

## 5. 硬件参考方案（供社区实现者）

> 本节仅供有条件的社区实现者参考。项目发起人不需要、也不被期望购买任何硬件；**没有任何硬件也可以运行本仓库的 Phase 1 骨架**（模拟设备 + 桌面演示）。

### 5.1 初期（Phase 1–2）：低成本

| 用途 | 参考硬件 | 检索到的价格 | 来源与日期 |
| --- | --- | --- | --- |
| 主控/开发机 | 开发者已有的电脑或笔记本 | 无需新增 | — |
| HA 主机（可选） | 已有电脑/迷你主机运行 Home Assistant；或 Raspberry Pi 5 4GB | Pi 5 4GB 官方美国标价 $110 | 【来源】https://linuxvox.com/blog/raspberry-pi-cost-guide/ （标注价格截至 2026-12-15）。注意：2026 年内存涨价使树莓派明显变贵 |
| 语音输入（最省） | 电脑麦克风；或 XIAO ESP32-S3 Sense（板载数字麦克风） | XIAO ESP32-S3 Sense 约 $12.59–$13.99 | 【来源】https://www.seeedstudio.com/XIAO-ESP32S3-Sense-p-5639.html （2026-12-16 检索） |
| 语音卫星（可选） | Home Assistant Voice Preview Edition | $59.00（Seeed，未含增值税） | 【来源】https://www.seeedstudio.com/Home-Assistant-Voice-p-6998.html ；数据手册更新于 2026-11-24 |
| 灯光：可寻址灯带 | WS2812B 灯带 + ESP32 + WLED | 5m/60 灯每米灯带价格因地区差异大：印度零售页约 ₹749；欧洲零售页约 €83.91（缺货） | 【来源】https://www.rytronics.in/product/ws2812b-led-strip-5v-60-leds-m-5-meter-pack-addressable-rgb-neopixel/ ，https://funduino.com/en/products/ws2812b-led-strip-60-pixels-per-meter-5-v-expandable-5-m-long 。美元价格：未知；另需 5V 电源，价格未知 |
| 灯光：成品智能灯泡 | Philips Hue White and Color Ambiance A19 | $59.99/只（可能需要 Hue Bridge 或支持蓝牙） | 【来源】https://www.philips-hue.com/en-us/p/hue-white-and-color-ambiance-75w-a19-e26-smart-bulb/046677591168 （页面日期 2026-12-09） |
| 手势输入 | 电脑/笔记本摄像头 | 无需新增 | — |

**初期建议组合**【推断】：已有电脑 + 电脑麦克风 + 摄像头 + 模拟灯光（零成本）；有条件的实现者再加 ESP32 + WLED 灯带，或接入已有的 Home Assistant 与智能灯。

### 5.2 中期（Phase 3）：Wi-Fi CSI

| 用途 | 参考硬件 | 价格 | 来源 |
| --- | --- | --- | --- |
| CSI 节点 | ESP32-S3 / ESP32-C6 / ESP32-C5 开发板，2 块起（一发一收） | XIAO ESP32-C6 3 只装 $17.91；XIAO ESP32-S3 $7.49 | 【来源】https://www.seeedstudio.com/test-for-xiao.html （2026-12-16 检索） |
| ESP32-C5 | 厂商 CSI 排名第一、双频 | 未知（检索时 3 只装显示缺货） | 【来源】esp-techpedia CSI 页面；https://qualityrcparts.com/xiao-esp32-c3-c6-s3-c5/ |

### 5.3 后期（Phase 4）：AR / XR

| 设备 | 价格 | 备注 | 来源 |
| --- | --- | --- | --- |
| Meta Quest 3（透视 MR，WebXR + 手部追踪） | $599.99 | 头显形态，不是眼镜；适合作为空间交互原型平台 | 【来源】https://www.meta.com/quest/quest-3/ |
| Meta Ray-Ban Display | 约 $799（含 Neural Band） | 单目显示；开发开放性需进一步确认 | 【来源】https://buildforglasses.com/devices/meta-ray-ban-display/ |
| XREAL AURA（Android XR） | 约 $1,099 | 支持手势追踪 | 【来源】9to5google 2026-10-28 |
| Even Realities G2 | 未知 | 无摄像头；SDK 面向企业授权 | 【来源】https://hub.evenrealities.com/docs/enterprise |

**为什么 AR 眼镜放到后期**【推断】：
1. 价格高，且不同地区可得性不同，会抬高社区参与门槛；
2. SDK 开放程度不一，部分需要企业授权，与「不绑定单一厂商」的目标有冲突风险；
3. 场景 A 的核心难点（抓取、指代解析、目标判断、灯光联动）与显示设备无关，可以先在电脑上验证；
4. 硬件形态迭代快，过早绑定会浪费工作。
AR 接入通过抽象的「终端层」完成，使电脑、手机、XR 头显和 AR 眼镜都能作为客户端。

---

## 6. 软件架构和模块接口

### 6.1 架构

```
USER（语音 / 手势 / 指向 / 进入房间）
 ↓
终端层：AR 眼镜 · XR 头显 · 电脑摄像头+屏幕 · 手机 · 语音卫星 · ESP32 CSI 节点
 ↓  统一事件 Event {id, ts, type, source, principal, confidence, payload}
交互层 Interaction Layer
 ├── Voice Recognition      本地 ASR（sherpa-onnx / FunASR）或 HA Assist
 ├── Gesture Recognition    MediaPipe 手部关键点 → 手势事件
 └── Spatial Perception     指向 / 视线 / 位置
 ↓
AI 编排引擎 Orchestrator
 ├── 意图解析（规则 → 可选本地 LLM 规划）
 ├── 指代与目标解析（多模态融合：指示词 + 指向 + 上下文）
 ├── 动作计划与反馈生成
 ↓
安全与隐私门 Safety Gate：权限 · 关键操作确认 · 紧急停止 · 感知授权 · 审计
 ↓
环境引擎 Environment Engine
 ├── Device Integration：Home Assistant / MQTT / Matter（经 HA）适配器
 ├── Spatial Mapping：设备 ↔ 房间 ↔ 空间锚点
 └── Wi-Fi Sensing：CSI 节点输出的存在/活动状态
 ↓
REAL WORLD：智能灯光 · 智能家居 · 音频设备 · 电脑
```

与任务书参考结构一致，只增加了显式的「安全与隐私门」。

### 6.2 模块接口

详见 [architecture.md](architecture.md)。核心约定：

- **事件**（`schemas/event.schema.json`）：所有输入统一为 `Event`。
- **意图**：`Intent(name, slots)`，规则解析器与未来的 LLM 规划器共用。
- **设备适配器**：`apply(ref, action, params) -> state`、`get_state(ref)`、`close()`。
- **设备登记**（`schemas/device.schema.json`）：厂商无关，`binding.adapter` 决定执行路径。
- **显示反馈**：编排结果包含 `effects`，如 `{"type": "orb.transfer", "from": ..., "to": ...}`，供屏幕或 AR 客户端播放动画。

### 6.3 数据传输、延迟、依赖与硬件要求

| 链路 | 传输方式 | 延迟目标/估计 | 依赖 | 硬件 |
| --- | --- | --- | --- | --- |
| 麦克风 → ASR | 本地音频流 / Wyoming（局域网） | 流式 ASR 可持续输出；【估算】指令结束到文本约 0.2–1 s | sherpa-onnx / FunASR / HA | 电脑或语音卫星 |
| 摄像头 → 手势 | 本地视频帧 | 【估算】每帧 10–50 ms（取决于设备） | MediaPipe | 电脑摄像头 / XR 设备摄像头 |
| CSI 节点 → 环境引擎 | MQTT / UDP（局域网） | 【估算】0.1–1 s，取决于检测窗口 | esp-csi / ESPectre | ESP32 ×2 |
| 编排 → 安全门 → 适配器 | 进程内调用（Phase 1）；后期本地事件总线 | 毫秒级 | Python 标准库 | 电脑 / 主机 |
| 适配器 → HA / MQTT → 灯 | HTTP REST / WebSocket / MQTT | 【估算】局域网 10–300 ms | Home Assistant、MQTT broker | 智能灯 / WLED |
| 状态 → 显示端 | HTTP 轮询（Phase 1 网页）；后期 WebSocket | — | 浏览器 | 屏幕 / AR |

端到端（说话结束到灯光变化）目标：**< 1.5 s**【估算，需实测】。手势连续控制（如抬手调亮度）需要更低延迟，目标 < 200 ms【估算】。

### 6.4 依赖关系

- Phase 2 依赖 Phase 1 的事件、编排、安全和设备层；
- Phase 3 依赖设备层（MQTT）和安全门的授权机制；
- Phase 4 依赖 Phase 2 的手势事件和空间映射；
- Phase 5 依赖前面各阶段稳定下来的接口。

---

## 7. 初期技术栈及理由

| 领域 | 选择 | 理由 |
| --- | --- | --- |
| 核心语言 | **Python 3.11+** | AI/语音/视觉生态最好；贡献者门槛低；Phase 1 骨架零第三方依赖，任何有 Python 的电脑都能运行 |
| 意图解析 | **规则解析起步**，后期可选本地 LLM（Ollama 工具调用） | 确定性、可测试、完全本地；LLM 适合复杂指令，但输出必须经过同一安全门 |
| 语音识别 | **sherpa-onnx 或 FunASR（本地）**；语音卫星可经 HA Assist/Wyoming | 本地优先；中文支持好；避免依赖云端 Realtime API 的费用与隐私问题 |
| 智能家居 | **Home Assistant + MQTT（+ Matter 经 HA）** | 开放、厂商覆盖广、本地可控，避免绑定单一厂商 |
| 灯光效果 | **WLED 灯带** | 开源固件、逐灯控制，适合表现「光效移动」 |
| 手势 | **MediaPipe Hand Landmarker**（浏览器或 Python） | 成熟、跨平台、可在普通摄像头上实时运行 |
| 桌面演示前端 | **原生 HTML/Canvas + 标准库 HTTP 服务** | 无构建步骤，打开即用 |
| CSI | **esp-csi**；ESPectre 作为独立组件评估 | 官方工具；注意 GPLv3 边界 |
| AR | **WebXR 优先**，再评估具体眼镜 SDK | 跨设备、开放标准，降低绑定风险 |
| 许可证 | **Apache-2.0** | 宽松许可并包含专利授权条款，适合开放生态 |

---

## 8. 第一个可运行的 MVP（Phase 1，面向开发者的起点）

### 8.1 定位

MVP 是**给开发者的起点代码**：克隆后无需硬件即可运行，用来理解事件、编排、安全和适配器的结构，并在此基础上接入语音、手势和真实设备。它不是给项目发起人的自购演示套件。

### 8.2 范围

已实现：
- 中英文文本指令控制模拟灯光、音箱音量（开关、亮度、颜色、百分比、「所有灯」、多指令）；
- 场景 A 的文本/指向版本：
  - 「把它扔到厨房」：按语音中说出的目标转移；
  - 「把它扔到那边」：必须结合有效期内（默认 8 秒）的指向，选择离指向点最近的灯；没有指向时会提示用户先指向；
  - 转移时原位置灯关闭，目标灯打开，并继承亮度和颜色；输出 `orb.transfer` 动画效果；
- 安全：访客权限限制（guest 不能操作门锁）、关键设备（门锁）二次确认、紧急停止与解除、审计日志；
- 适配器：模拟设备、MQTT 发布、Home Assistant REST；
- 交互方式：命令行单条指令、交互式控制台、脚本化演示、桌面网页演示。

未实现（留给社区）：真实语音识别输入、真实硬件验证、手势识别后端（网页中有可选的 MediaPipe 摄像头示例，未实测）、CSI、AR。

### 8.3 没有 AR 眼镜时的场景 A 替代路径

1. 屏幕俯视平面图代替 AR 叠加，虚拟光球显示在当前所属灯的位置；
2. 鼠标移动或电脑摄像头中的食指位置代替手部指向；
3. 点击光球、捏合手势或「抓起光球」表示抓取；
4. 输入「把它扔到那边」（网页上的浏览器语音识别按钮可选用，但可能经过云端，仅作演示）；
5. 光球动画飞向目标，模拟灯光状态随之转移；有 WLED 灯带时可替换为真实光效。

这一路径是合理的：它验证的是场景 A 的核心逻辑（抓取、指代解析、目标选择、设备联动），显示设备可以后换。【推断】

### 8.4 向场景 A 演进

文本 → 本地语音；鼠标指向 → 摄像头手势指向 → XR/AR 手势与视线；模拟灯 → HA/MQTT/WLED；屏幕平面图 → AR 空间锚定。事件格式和编排逻辑保持不变。

### 8.5 运行与验证

见第 14 节（验证记录）。

---

## 9. GitHub 仓库结构

本仓库即为项目的起始仓库。结构见 [README](../README.md) 的「仓库结构」一节。

---

## 10. README、开发文档和初期任务列表

- [README.md](../README.md)
- [docs/development.md](development.md)
- [docs/architecture.md](architecture.md)
- [docs/roadmap.md](roadmap.md)
- [docs/tasks.md](tasks.md)
- [CONTRIBUTING.md](../CONTRIBUTING.md)、[CODE_OF_CONDUCT.md](../CODE_OF_CONDUCT.md)、[SECURITY.md](../SECURITY.md)
- [LICENSE](../LICENSE)：Apache-2.0 标准文本

骨架验证结果见第 14 节。

---

## 11. 开发成本、时间及主要风险

### 11.1 人力与时间【估算】

以下按「有经验的开发者」估算，实际取决于社区投入：

| 阶段 | 估算工作量 | 说明 |
| --- | --- | --- |
| Phase 1 完整版（本地语音 + 真实 HA/MQTT 灯 + 场景 A 说出目标版） | 1 名开发者约 3–6 周 | 骨架已完成基础部分 |
| Phase 2 手势 + 桌面版场景 A/B | 1–2 名开发者约 1.5–3 个月 | 包括评测与调参 |
| Phase 3 CSI 存在/运动 + 授权 + 场景 C | 1–2 名有嵌入式经验的开发者约 2–4 个月 | 跨环境评测耗时 |
| Phase 4 AR/XR 集成 | 1–2 名 XR 开发者约 3–6 个月 | 取决于可获得的设备与 SDK |
| Phase 5 生态 | 持续 | 社区治理与文档 |

### 11.2 资金成本

- 软件开发本身：使用开源工具，无必要的软件授权费用；如使用云端语音/LLM 会产生按量费用（见 OpenAI 价格页）。
- 硬件：由社区实现者自愿准备，参考第 5 节；纯软件贡献者不需要任何硬件。
- 项目发起人：无采购成本。

### 11.3 主要风险

| 风险 | 影响 | 缓解 |
| --- | --- | --- |
| 社区参与不足 | 项目停滞 | 清晰的入门任务、零硬件可运行、公开演示视频、good first issue |
| 多模态误触发 / 指代错误 | 体验差、误操作 | 置信度阈值、确认机制、可撤销、评测集 |
| CSI 跨环境不稳定 | 场景 C 效果不达预期 | 限定为存在/运动，现场校准，公开实测数据，不夸大 |
| AR 设备昂贵且开放程度不一 | Phase 4 门槛高 | 终端层抽象、WebXR 优先、桌面替代路径 |
| 隐私问题（语音、摄像头、CSI） | 信任受损 | 本地优先、默认关闭感知、授权开关、审计 |
| 安全风险（AI 误控门锁等） | 物理安全 | 安全门、关键操作确认、急停、最小权限 |
| 许可证冲突（GPLv3 组件） | 合规问题 | 进程/协议边界隔离，引入前审查 |
| 专利风险 | 衍生商业化受限 | FTO 检索（见 1.6） |
| 维护者精力 | 代码质量下降 | 模块化、测试、多人维护 |
| 硬件价格波动（如 2026 年树莓派涨价） | 实现成本上升 | 优先使用已有电脑，硬件清单保持可替换 |

---

## 12. 潜在创新价值与已被覆盖的部分

### 12.1 已被现有工作覆盖

- 语音控制智能家居：HA Assist、各商业语音助手。【来源】
- 摄像头手部追踪与手势识别：MediaPipe 等。【来源】
- Wi-Fi CSI 存在/运动检测：esp-csi、ESPectre 等。【来源】
- 语音 + 指向的多模态交互概念：1980 年 Put-That-There。【来源】
- AR 控制 IoT 设备、AR 中操控虚拟物体：商业产品与专利已有布局。【来源】1.4、1.6 节
- 智能家居平台与协议：HA、MQTT、Matter、WLED。【来源】

### 12.2 潜在创新价值【推断】

1. **开放的多模态空间交互协议**：统一语音、手势、指向、CSI 事件与空间坐标的开放规范，本身可以成为生态基础。
2. **「虚拟物体 ↔ 物理设备」映射层**：把 AR 中的虚拟光球与现实灯具建立可配置、可迁移的对应关系，并支持「光效转移」这类跨设备的连续反馈。
3. **指示代词的时空融合策略**：在消费级硬件上，以可解释的方式把「它」「那边」与抓取状态、指向时刻对齐，并给出公开评测。
4. **面向物理世界的 AI 安全门**：为 LLM/语音/手势共同驱动的物理操作提供统一的权限、确认、急停与审计机制，可作为开放参考实现。
5. **隐私友好的 Wi-Fi 感知接入规范**：默认关闭、显式授权、本地处理、最小输出（只输出状态，不输出原始 CSI）。
6. **不绑定终端的空间交互体验**：同一交互逻辑可在电脑、手机、XR 头显、AR 眼镜上运行，降低参与门槛。
7. **开放社区与可复现实验**：公开场景 A/B/C 的评测方法与数据（在合规前提下），推动该领域从演示走向可复现。

创新点主要在**整合方式、开放协议、安全与隐私设计、可复现性**，而不是单个感知算法。

---

## 13. 面向社区的协作方案

### 13.1 角色

- **发起人**：维护愿景、价值判断和优先级，不需要编写代码或采购硬件。
- **维护者**：审核 PR、管理版本、维护架构一致性与安全原则。
- **模块负责人**：语音、手势、CSI、AR、设备适配、文档等方向各有负责人。
- **贡献者**：认领任务、提交代码、实验报告、文档与翻译。
- **硬件实现者**：自愿准备设备，验证真实硬件并记录结果。

### 13.2 协作方式

- 使用 Issue 跟踪任务，按 `phase-1` … `phase-5`、`good first issue`、`help wanted`、`hardware`、`research` 等标签分类；
- 使用 Discussions 讨论设计提案（较大改动先写提案再实现）；
- 每个阶段结束时发布可演示版本和演示视频；
- 实验报告使用统一模板（`.github/ISSUE_TEMPLATE/experiment.md`），注明环境、成功率、延迟和失败案例；
- 贡献遵循 DCO（`Signed-off-by`），许可证 Apache-2.0。

### 13.3 分阶段推进

按 [roadmap.md](roadmap.md) 执行，每个阶段都要有「没有昂贵硬件也能复现」的路径，并达到明确的验收条件后进入下一阶段。

### 13.4 吸引有能力的开发者

- **低门槛**：零依赖、零硬件即可运行和测试；
- **清晰任务**：任务列表标注难度与验收标准，提供 good first issue；
- **可见成果**：场景 A 的演示效果直观，适合传播；
- **研究价值**：多模态融合、CSI 评测、隐私感知等方向可产出公开实验与论文；
- **开放治理**：透明决策、尊重贡献者、鼓励多语言参与；
- **跨社区联动**：与 Home Assistant、ESPHome、ESP32 CSI、WebXR 等社区交流（由维护者在项目公开后自行决定，本文档不代表已进行任何联系）。

---

## 14. 验证记录（2026-12-16，北京时间）

环境：Linux，Python 3.13.5，Node.js 24（仅用于 JS 语法检查）。

| 验证项 | 方式 | 结果 |
| --- | --- | --- |
| 单元/集成测试 | `python3 -m unittest discover -s tests -v` | 17 个测试全部通过 |
| 场景 A 脚本演示 | `PYTHONPATH=src python3 -m openreality demo-scene-a` | 通过：指向后「把它扔到那边」将光效从客厅转移到书房；权限拒绝、确认、急停均按预期工作 |
| 命令行单条指令 | `openreality say ...` | 通过 |
| 交互式控制台 | `repl` + `/point` | 通过 |
| 网页演示服务 | 启动 `serve`，HTTP 调用 `/`、`/api/command`、`/api/event` | 通过：鼠标指向 + 「把它扔到那边」转移到厨房灯带 |
| 安装为命令 | `pip install .` 后运行 `openreality` | 通过 |
| 网页 JS 语法 | `node --check` | 通过 |
| MQTT 适配器 | 本地模拟 MQTT broker | 通过（收到 CONNECT 与 PUBLISH） |
| Home Assistant 适配器 | 本地模拟 HA REST 服务 | 通过（含错误令牌时返回失败） |
| 浏览器中实际打开网页、摄像头手势、浏览器语音 | 未在浏览器中人工测试 | **未验证** |
| 真实 Home Assistant、MQTT broker、真实灯具、麦克风语音 | 无硬件/未部署 | **未验证** |

---

## 15. 参考来源汇总

- WiSee：https://wisee.cs.washington.edu/
- IEEE 802.11bf-2025：https://ieeexplore.ieee.org/document/10945622
- esp-csi：https://github.com/espressif/esp-csi
- ESP-CSI 方案介绍：https://docs.espressif.com/projects/esp-techpedia/en/latest/esp-friends/solution-introduction/esp-csi/esp-csi-solution.html
- ESPectre：https://github.com/francescopace/espectre
- esphome-wifi-csi：https://github.com/PeterkoCZ91/esphome-wifi-csi
- Person-in-WiFi 3D：https://www.computer.org/csdl/journal/tp/5555/01/11556388/2hbkFLqbBIs
- RePos：https://arxiv.org/html/2607.02986v1
- RuView：https://github.com/ruvnet/wifi-densepose
- MediaPipe Hand Landmarker：https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker
- Put-That-There：https://www.media.mit.edu/publications/put-that-there-voice-and-gesture-at-the-graphics-interface/
- Home Assistant REST API：https://www.home-assistant.io/developers/rest_api/
- Home Assistant WebSocket API：https://www.home-assistant.io/developers/websocket_api/
- Wyoming：https://www.home-assistant.io/integrations/wyoming/
- HA LLM：https://www.home-assistant.io/integrations/llm/
- HA MCP Server：https://www.home-assistant.io/integrations/mcp_server/
- HA Matter：https://www.home-assistant.io/integrations/matter/
- WLED 集成：https://www.home-assistant.io/integrations/wled/
- sherpa-onnx：https://github.com/k2-fsa/sherpa-onnx
- FunASR：https://github.com/modelscope/FunASR
- OpenAI 价格：https://developers.openai.com/api/docs/pricing
- Ollama 工具调用：https://docs.ollama.com/capabilities/tool-calling
- XREAL AURA：https://9to5google.com/2026/10/28/xreal-aura-is-coming-in-november-with-a-special-200-off-launch-discount/
- Meta Quest 3：https://www.meta.com/quest/quest-3/
- Meta Ray-Ban Display：https://buildforglasses.com/devices/meta-ray-ban-display/
- Even G2：https://hub.evenrealities.com/docs
- 专利：见 1.6 节
- 价格来源：见第 5 节

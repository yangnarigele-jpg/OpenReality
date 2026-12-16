# 贡献指南 / Contributing

感谢你考虑参与 OpenReality。本项目完全开源（Apache-2.0），欢迎全球开发者参与研究、开发、修改和扩展。

## 可以贡献什么

- 代码：核心编排、设备适配器、语音、手势、Wi-Fi CSI、AR 客户端。
- 实验与数据：在你自己的环境中复现实验，报告成功率、延迟、失败案例（请勿上传他人的隐私数据）。
- 文档与翻译：README、教程、硬件搭建指南。
- 硬件适配：新的智能灯、音箱、开发板、AR/XR 设备。
- 评测：为场景 A/B/C 设计可复现的评测脚本。

## 开发流程

1. Fork 仓库并创建分支：`git checkout -b feat/short-name`
2. 安装（可选）：`pip install -e .`；Phase 1 骨架只依赖 Python 3.11+ 标准库。
3. 运行测试：`python -m unittest discover -s tests -v`
4. 提交前确认：
   - 新功能带测试或可复现的演示步骤；
   - 不提交任何密钥、令牌、家庭网络信息（Home Assistant 令牌只通过环境变量 `OPENREALITY_HA_TOKEN` 传入）；
   - 涉及人体感知（摄像头、麦克风、Wi-Fi CSI）的功能默认关闭，并提供明确的授权开关；
   - 任何能改变物理世界的新动作都必须经过 `SafetyGate`（权限、确认、急停）。
5. 发起 Pull Request，说明动机、改动、验证方式。

## 提交规范

- 提交信息建议使用约定式格式：`feat:`、`fix:`、`docs:`、`test:`、`refactor:`。
- 代码注释可使用中文或英文。

## 许可证与贡献者声明

提交贡献即表示你同意以 Apache-2.0 许可发布该贡献（见 LICENSE 第 5 条）。项目采用 [Developer Certificate of Origin](https://developercertificate.org/)（DCO）：请在提交中加入 `Signed-off-by: 姓名 <邮箱>`。

## 行为准则

请遵守 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

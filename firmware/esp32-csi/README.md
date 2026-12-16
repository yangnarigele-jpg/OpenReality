# ESP32 CSI 固件（Phase 3 占位）

本目录预留给 Wi-Fi CSI 采集节点固件与配置。Phase 3 开始前不包含代码。

计划复用的上游项目（许可证需在引入前逐一核对）：

- Espressif esp-csi（官方 CSI 示例与 esp-radar）：https://github.com/espressif/esp-csi
- ESPectre（ESP32 CSI 运动检测，支持 ESPHome/MQTT/Matter，GPLv3）：https://github.com/francescopace/espectre

注意：GPLv3 代码不能直接并入 Apache-2.0 代码库；可通过独立进程、MQTT 消息或 ESPHome 外部组件方式集成，并保持许可证边界清晰。

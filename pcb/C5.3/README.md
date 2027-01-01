# Float 35 · C5.3 PCB 工程说明

本目录为 **Float 35 C5.3** 最终签核版主板（`Main`）与后板（`Rear`）KiCad 工程、嘉立创生产包及验证结果。

## 主板关键规格

- **板幅与叠层**：`87.0 × 32.5 × 1.60 mm`，4 层 FR4（`F.Cu / In1.Cu / In2.Cu / B.Cu`），OSP 表面处理，过孔孔径 `0.30 mm`，`Via-in-Pad = 0`。
- **100% 全单面底贴 SMT、零手焊、零 DNP**：`Top (F.Cu) = 0` 贴片（且无任何 DNP 裸焊盘与插件针脚），`Bottom (B.Cu) = 174` 贴片（含 AMOLED 板对板座 `J1 C5597563` 与升级为卧贴 SMT 的电池座 `J3 MX1.25-2PWT C52037386`）；整板单次过炉，收板即用。
- **称重与屏幕硬连简化**：
  - `J4 / J5` 按万用表与实物照片锁定的 **方案 B**（`1=红 AV3/E+`、`2=绿 S+`、`3=黑 GND/E-`、`4=白 S-`）直接铜箔硬连，移除 12 颗 DNP 0603 跳线（`R121–R126`、`R131–R136`）。
  - `U6` AMOLED `ELVDD / ELVSS` 直接铜箔连通，移除 `R31 / R32` DNP 隔离跳线（保留 `TP2 / TP3` 测试点）。
  - 移除死 DNP 焊盘（`R58 / R59 / RN3`）、未用 `CSI_R`（`R52`）及 7 颗 C4 遗留冗余并联电容（`C105 / C113 / C6 / C15 / C9 / C72 / C74`）。
- **前缘 `1.2 mm` 开放滑入式排线槽**：位于 `x=[54.1, 55.3], y=[20.1..32.5]`（内端 `R0.60 mm` 圆角、前缘双 `R0.50 mm` 倒角），槽边最小铜距 **`0.308 mm`**（`>= 0.250 mm`），南板边最小铜距 **`0.275 mm`**。

## 后板（Rear）关键规格

- **100% 全单面顶贴 SMT**：`24.8 × 16.6 mm`，`Top (F.Cu) = 7` 器件（6 种全现货料：`J1`、`J2 HC-SH1.0-6PWT`、`SW1`、`R1/R2 5.1k`、`U1 USBLC6-2SC6 C7519`、`C1 1µF 0402 C52923`），`Bottom (B.Cu) = 0` 器件。
- 移除过度保护件 `D2/D3`（CC1/CC2 仅接纯电阻）、`F1`（1.25A 一次性保险丝），以单颗基础库 `USBLC6-2SC6` 合并替代 `D1 + D4 + D5`（完整保留 `VBUS + D+ + D-` ESD 防护），`Via-in-Pad = 0`。

## 严格签核与仿真摘要

| 验证项 | 结果 | 关键数值 |
|---|---|---|
| Main KiCad ERC / DRC（`--severity-all --all-track-errors --schematic-parity --exit-code-violations`） | **PASS (`0/0/0/0`)** | 0 违例 / 0 未连线 / 0 一致性差异 |
| Rear KiCad ERC / DRC（`--severity-all --all-track-errors --schematic-parity --exit-code-violations`） | **PASS (`0/0/0/0`)** | 0 违例 / 0 未连线 / 0 一致性差异 |
| 182 颗器件 3D 布尔干涉（含 `50°` 铝框/底板/尼龙） | **PASS** | `0.0000 mm³`（最小壁隙 `C56 +0.87 mm`，`U1 +1.09 mm`，`J5 +1.54 mm`） |
| KiPI 4 层 FEM IR-Drop | **PASS** | `V33` 铜箔 `60.99 mV`（全回路 `78.96 mV`）；`HP 1.2V` `25.79 mV`（全回路 `33.17 mV`）；`CS1237 GND` 弹跳 `156 / 184 µV` |
| 瞬态 ODE（软启动 / 拔 USB 切换） | **PASS** | 软启动 `VAON min = 3.316 V`（跌落 `13.7 mV`）；拔 USB `Q3 ON = 2.58 ms`，`Vsys_min = 2.92 V` |
| MIPI DSI 4 线等长与露铜窗 | **PASS** | `CK Δ = 0.001 mm`、`D0 Δ = 0.033 mm`、4 线总极差 `0.033 mm`；`ESP32 P4X` `B.Mask` 露铜完整 |

## 目录结构

- `Main/` — 主板 KiCad 9 源码、全部 182 颗 3D STEP 模型、`layout.json` 与 `Copper.csv`
- `Rear/` — 后接口板 KiCad 9 源码与 3D 模型
- `Production/` — 嘉立创单面 SMT 直接下单包（`Float35-C5.3-Main-Gerber.zip`、`C5.3-JLC-BOM.csv`、`C5.3-JLC-CPL.csv`、方位与明细表）
- `View/` — 原理图 PDF、2D 顶/底视图与 3D PCBA 渲染图
- `Checks/` — `Main-ERC.json` / `Main-DRC.json` 签核原始输出
- `src/` — C5.3 结构构建、3D 碰撞审计、KiPI 仿真与产线导出脚本

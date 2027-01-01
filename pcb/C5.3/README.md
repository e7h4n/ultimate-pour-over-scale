# Float 35 · C5.3 PCB 工程说明

本目录为 **Float 35 C5.3** 最终签核版主板（`Main`）与后板（`Rear`）KiCad 工程、嘉立创生产包及验证结果。

## 主板关键规格

- **板幅与叠层**：`87.0 × 32.5 × 1.60 mm`，4 层 FR4（`F.Cu / In1.Cu / In2.Cu / B.Cu`），OSP 表面处理，过孔孔径 `0.30 mm`，`Via-in-Pad = 0`。
- **100% 全单面底贴 SMT**：`Top (F.Cu) = 0` 贴片，`Bottom (B.Cu) = 181` 贴片（含 AMOLED 板对板座 `J1 C5597563`），仅 `J3` 1 颗手焊插件；整板单次过炉。
- **前缘 `1.2 mm` 开放滑入式排线槽**：位于 `x=[54.1, 55.3], y=[20.1..32.5]`（内端 `R0.60 mm` 圆角、前缘双 `R0.50 mm` 倒角），槽边最小铜距 **`0.308 mm`**（`>= 0.250 mm`），南板边最小铜距 **`0.275 mm`**。
- **相对 C5.2 的最小改动**：保留完整 `87.0 × 32.5 mm` 板幅及高速 MIPI 布线，仅将 `J5` 北移 `1.00 mm`、`C57`（`0402`）移至 `(76.40, 27.40)`，并绕行开放槽北端重布跨槽网络。

## 严格签核与仿真摘要

| 验证项 | 结果 | 关键数值 |
|---|---|---|
| KiCad ERC（`--severity-all --exit-code-violations`） | **PASS (`0`)** | 0 违例 |
| KiCad DRC（`--all-track-errors --schematic-parity`） | **PASS (`0`)** | 0 违例 / 0 未连线 / 0 一致性差异 |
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

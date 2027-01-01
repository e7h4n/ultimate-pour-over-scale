# Float 35 · C5.3

[设计准则](DESIGN.md) · 提壶前，值得多看一眼。提壶后，一眼就够。

双路称重手冲咖啡秤。ESP32-P4X 负责双路称重、4.01″ AMOLED 显示、NFC 豆袋识别与内置 Flash 冲煮记录；ESP32-C6 负责 BLE 与触摸唤醒。

## C5.3 核心变更（方案 C 单斜面悬空壳体 + 全单面底贴主板）

- **前悬空单斜面外观**：保留左右 `14°` 侧壁与原版后部机械结构，前脸改为 **`2.0 mm` 上唇 + 纯单段 `50°` 整体斜切**，底板与前脚垫同步后移 `14.0 mm`，实现 **`22.0 mm` 前悬挑**（原版 `8.0 mm` 的 `2.8×`），铝合金前壁厚 `1.25 mm`。
- **100% 全单面底贴主板（`87.0 × 32.5 mm`，4 层 OSP）**：`Top = 0` 贴片、`Bottom = 181` 贴片（含 `J1` `C5597563`），仅 `J3` 1 颗手焊插件，仅需单次 SMT 回流。内衬主板槽后移 `+1.30 mm`、抬高 `+0.90 mm`（`Y=[-136.50, -104.00], Z=[16.65, 18.25]`），完整保留板幅与高速布线。
- **`1.2 mm` 前缘开放滑入式排线槽**：位于板前缘 `x=[54.1, 55.3], y=[20.1..32.5]`（内端 `R0.60 mm` 圆角、入口双 `R0.50 mm` 防刮倒角），`0.2 mm` AMOLED 软排线可直接从前缘侧向滑入并接入底面 `J1`，免硬穿刚性连接器。
- **全项零违例签核**：`kicad-cli sch erc` / `pcb drc --all-track-errors --schematic-parity` 双项 `0` 违例；12 对结构件与全部 182 颗实体器件 3D 布尔碰撞均为 `0.0000 mm³`；KiPI 4 层 FEM 电源压降、瞬态 ODE 与 DFM 全项通过。

| 入口 | 文件 |
|---|---|
| 整机 3D | [整机装配模型 Assembly.glb](mechanical/PCB-C5.3/Assembly.glb) · [结构与 CNC 说明](mechanical/README.md) · [主板板框 STEP](mechanical/PCB-C5.3/Main-PCB.step) |
| CNC 机加 | [铝框 Frame.step](mechanical/CNC/Frame.step) · [底板 Base.step](mechanical/CNC/Base.step) · [尼龙中框 Frame-Nylon.step](mechanical/Parts/Frame-Nylon.step) |
| 采购与生产 | [整机 BOM](bom/Float35.csv) · [嘉立创单面 SMT BOM](bom/C5.3/Main-JLC-BOM.csv) · [贴片坐标 CPL](bom/C5.3/Main-JLC-CPL.csv) · [Gerber](pcb/C5.3/Production/Float35-C5.3-Main-Gerber.zip) · [线束针序](bom/C5.3/Harness.csv) |
| 主板设计 | [KiCad 工程](pcb/C5.3/Main/Main.kicad_pro) · [原理图 PDF](pcb/C5.3/View/Main.pdf) · [3D 底面渲染](pcb/C5.3/View/Main-PCBA-Bottom.png) · [3D 轴测渲染](pcb/C5.3/View/Main-PCBA-Iso.png) |
| 后板设计 | [KiCad 工程](pcb/C5.3/Rear/Rear.kicad_pro) · [原理图 PDF](pcb/C5.3/View/Rear.pdf) · [正面](pcb/C5.3/View/Rear-F.png) · [背面](pcb/C5.3/View/Rear-B.png) |
| 校验与固件 | [PCB 工程说明](pcb/C5.3/README.md) · [ERC/DRC 报告](pcb/C5.3/Checks/Main-DRC.json) · [首件检查表](pcb/C5.3/Assembly/first-article.csv) · [固件与校准](firmware/README.md) |
| 风味图鉴 | [73 组素材](assets/flavor/README.md) · [图鉴总览](assets/flavor/flavor_atlas_73.png) · [豆袋标签](pcb/C5.3/NFC/README.md) |

![Float 35 C5.3 主板 3D 轴测](pcb/C5.3/View/Main-PCBA-Iso.png)

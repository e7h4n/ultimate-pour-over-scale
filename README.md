# Float 35 · C5.8 结构试装版

[设计准则](DESIGN.md) · 提壶前，值得多看一眼。提壶后，一眼就够。

双路称重手冲咖啡秤。ESP32-P4X 负责双路称重、4.01″ AMOLED 显示、NFC 豆袋识别与内置 Flash 冲煮记录；ESP32-C6 负责 BLE 与触摸唤醒。

## 当前试装版

沿用 `C5.3` 目录。主板与后板版本为 `A5-R4E-C5.8`。[打样前检查与装配顺序](pcb/C5.3/Assembly/C5.8.md)。仅完成数字试装，暂不批量或封胶。 先验证实际屏幕排线、天线、称重噪声、按键行程和前角旷量。

- 主板 87 × 32.5 × 1.60 mm，四层，198 件全部底贴。J3 为两芯贴片座。
- 保留铝框外形和玻璃，前两只内耳后移。在壳外装屏幕、尼龙中框和主板，扣合 J1、插 J9 和 J7 后垂直放入。铝框和中框用前二后四共六颗螺丝固定，前端不点胶、不加卡扣或垫片。保留两根钢条和玻璃与中框的粘接。见[排线剖面](pcb/C5.3/View/Main-FPC.svg)与[入壳记录](pcb/C5.3/Checks/Module-fit.txt)。
- U16 集成 PN7160A1HN，H08 改用 DF58，H01 两端均改用 DF52，H05 保留 Molex。Molex 1462360111 置于中框与玻璃之间。见[天线及调试](pcb/C5.3/NFC/README.md)和[首件检查](pcb/C5.3/Assembly/first-article.csv)。

| 入口 | 文件 |
|---|---|
| 整机 3D | [整机装配模型 Assembly.glb](mechanical/PCB-C5.3/Assembly.glb) · [结构与 CNC 说明](mechanical/README.md) · [主板板框 STEP](mechanical/PCB-C5.3/Main-PCB.step) |
| CNC 机加 | [铝框 Frame.step](mechanical/CNC/Frame.step) · [底板 Base.step](mechanical/CNC/Base.step) · [尼龙中框 Frame-Nylon.step](mechanical/Parts/Frame-Nylon.step) |
| 采购与生产 | [整机 BOM](bom/Float35.csv) · [嘉立创单面 SMT BOM](bom/C5.3/Main-JLC-BOM.csv) · [贴片坐标 CPL](bom/C5.3/Main-JLC-CPL.csv) · [Gerber](pcb/C5.3/Production/Float35-C5.3-Main-Gerber.zip) · [线束针序](bom/C5.3/Harness.csv) |
| 主板设计 | [KiCad 工程](pcb/C5.3/Main/Main.kicad_pro) · [原理图 PDF](pcb/C5.3/View/Main.pdf) · [3D 底面渲染](pcb/C5.3/View/Main-PCBA-Bottom.png) · [3D 轴测渲染](pcb/C5.3/View/Main-PCBA-Iso.png) |
| 后板设计 | [KiCad 工程](pcb/C5.3/Rear/Rear.kicad_pro) · [原理图 PDF](pcb/C5.3/View/Rear.pdf) · [正面](pcb/C5.3/View/Rear-F.png) · [背面](pcb/C5.3/View/Rear-B.png) |
| 校验与固件 | [PCB 工程说明](pcb/C5.3/README.md) · [ERC/DRC 报告](pcb/C5.3/Checks/Main-DRC.json) · [首件检查表](pcb/C5.3/Assembly/first-article.csv) · [固件与校准](firmware/README.md) |
| 风味图鉴 | [73 组素材](assets/flavor/README.md) · [图鉴总览](assets/flavor/flavor_atlas_73.png) · [豆袋标签](pcb/C5.3/NFC/README.md) |

![Float 35 C5.8 主板 3D 轴测](pcb/C5.3/View/Main-PCBA-Iso.png)

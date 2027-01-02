# Float 35 · U116 一体框 · U116.1 主板

[设计准则](DESIGN.md) · 提壶前，值得多看一眼。提壶后，一眼就够。

双路称重手冲咖啡秤。ESP32-P4X 负责双路称重、4.01″ AMOLED 显示、NFC 豆袋识别与内置 Flash 冲煮记录；ESP32-C6 负责 BLE 与触摸唤醒。

## 当前试装版

**当前为数字试装版，尚未通过实物首件验证。** 主板为 U116.1，后接口板沿用 C5.8。目录名 C5.3 及工厂文件名沿用历史约定。核对已送样的两块板请使用 [C5.8 快照](https://github.com/e7h4n/ultimate-pour-over-scale/tree/a35e6c855cf34aaf7bd271552ebbd27217af6a31)。

- [116 mm 一体铝框](mechanical/README.md)保留前斜面，前缘收短 0.30 mm。支撑与外框一体加工，主板从下方锁两颗 M2×5。去掉尼龙中框、钢条和六颗中框螺丝。
- [主板变化图](pcb/C5.3/View/Float35-U116.1.pdf)标出排线槽、J9 让位及安装孔。198 个底贴位保持原位。H08 两根引线并排贴底固定。
- [A1 mini 试装框](mechanical/U116/Print/U116-A1mini.3mf)和[空板量规](mechanical/U116/Print/Board-gauge.3mf)分盘打印。先断电干装，确认排线、玻璃、螺母和称重活动间隙。另附 [C1 光学胶裁切台](mechanical/Tooling/Float-OCA-C1/)。

| 入口 | 文件 |
|---|---|
| 整机 3D | [整机装配模型 Assembly.glb](mechanical/PCB-C5.3/Assembly.glb) · [结构与 CNC 说明](mechanical/README.md) · [主板板框 STEP](mechanical/PCB-C5.3/Main-PCB.step) |
| CNC 机加 | [铝框 Frame.step](mechanical/CNC/Frame.step) · [底板 Base.step](mechanical/CNC/Base.step) · [玻璃 Glass.step](mechanical/Parts/Glass.step) |
| 采购与生产 | [整机 BOM](bom/Float35.csv) · [嘉立创单面 SMT BOM](bom/C5.3/Main-JLC-BOM.csv) · [贴片坐标 CPL](bom/C5.3/Main-JLC-CPL.csv) · [Gerber](pcb/C5.3/Production/Float35-C5.3-Main-Gerber.zip) · [线束针序](bom/C5.3/Harness.csv) |
| 主板设计 | [KiCad 工程](pcb/C5.3/Main/Main.kicad_pro) · [原理图 PDF](pcb/C5.3/View/Main.pdf) · [3D 底面渲染](pcb/C5.3/View/Main-PCBA-Bottom.png) · [3D 轴测渲染](pcb/C5.3/View/Main-PCBA-Iso.png) |
| 后板设计 | [KiCad 工程](pcb/C5.3/Rear/Rear.kicad_pro) · [原理图 PDF](pcb/C5.3/View/Rear.pdf) · [正面](pcb/C5.3/View/Rear-F.png) · [背面](pcb/C5.3/View/Rear-B.png) |
| 校验与固件 | [PCB 工程说明](pcb/C5.3/README.md) · [ERC/DRC 报告](pcb/C5.3/Checks/Main-DRC.json) · [首件检查表](pcb/C5.3/Assembly/first-article.csv) · [固件与校准](firmware/README.md) |
| 风味图鉴 | [73 组素材](assets/flavor/README.md) · [图鉴总览](assets/flavor/flavor_atlas_73.png) · [豆袋标签](pcb/C5.3/NFC/README.md) |

![Float 35 U116.1 主板 3D 轴测](pcb/C5.3/View/Main-PCBA-Iso.png)

# Float 35 · A5 R3

[设计准则](DESIGN.md) · 提壶前，值得多看一眼。提壶后，一眼就够。

双路称重手冲秤。P4X 负责称重、显示、读卡和记录，C6 负责蓝牙和触摸唤醒。主板和后板均为四层，表面处理采用 OSP，过孔孔径统一为 0.30 mm。

**当前处于首件验证阶段，暂缓投板。** 先由板厂复核主板最小 0.065 mm 单侧焊环与塞油工艺。核实称重梁的桥型、针序和激励上限，再验证电池保护与温度脚、屏幕断电后的触摸唤醒，以及装壳后的 NFC 读距。逐项记录在[首件检查表](pcb/A5-R3/Assembly/first-article.csv)。

| 入口 | 文件 |
|---|---|
| 整机 | [装配模型](mechanical/PCB-A5-R3/Assembly.glb) · [机加工与试装](mechanical/README.md) · [PCBA STEP](mechanical/PCB-A5-R3/PCBA.step) |
| 采购 | [整机 BOM](bom/Float35.csv) · [两板器件](bom/A5-R3/BOM.csv) · [线束及针序](bom/A5-R3/Harness.csv) · [NFC 选型](bom/A5-R3/NFC.csv) |
| 主板 | [KiCad 工程](pcb/A5-R3/Main/Main.kicad_pro) · [原理图](pcb/A5-R3/View/Main.pdf) · [正面](pcb/A5-R3/View/Main-F.png) · [背面](pcb/A5-R3/View/Main-B.png) |
| 后板 | [KiCad 工程](pcb/A5-R3/Rear/Rear.kicad_pro) · [原理图](pcb/A5-R3/View/Rear.pdf) · [正面](pcb/A5-R3/View/Rear-F.png) · [背面](pcb/A5-R3/View/Rear-B.png) |
| 打样 | [制板与贴装](pcb/A5-R3/README.md#制板与贴装) · [首件检查](pcb/A5-R3/Assembly/first-article.csv) · [测试点坐标](pcb/A5-R3/Firmware/Probe.csv) |
| 验证 | [电路与复算](pcb/A5-R3/README.md) · [无电测量](pcb/A5-R3/Assembly/unpowered.csv) · [校准与固件构建](firmware/README.md) |
| 风味图 | [73 组素材](assets/flavor/README.md) · [图鉴](assets/flavor/flavor_atlas_73.png) · [豆袋标签](pcb/A5-R3/NFC/README.md) |

整机 BOM 按总成计数。电子 BOM 按位号展开。线束表的每一行代表一个连接或一根导线。NFC 表中标为主板已含或随模块附送的物料只计一次。

![A5 R3 主板背面](pcb/A5-R3/View/Main-B.png)

# Float 35 物料清单

> **A5 R3 工程验证版**　[主板与尾板](A5-R3/BOM.csv) · [NFC 试样](A5-R3/NFC.csv) · [线束](A5-R3/Harness.csv)。主板 J9 采用反序线。R3 采购和装配请先核对[未决项](../pcb/A5-R3/README.md)。

[整机 BOM](Float35.csv) · [CNC 原件](../mechanical/CNC/) · [整机模型](../mechanical/) · [装配图](../mechanical/View/Float35.png)

整机表按每台所需零件、总成和辅料分组。表内的 STEP 名称可在[装配索引](../mechanical/Checks/Float35.csv)查到对应单件。92 个命名项已各归入一行。模型把同一物料拆成多个实体的情况包括屏幕软排线、隔热膜与胶层、原厂线及护套。按总成计数，避免重复买料。

## 先选一个电子版本

| 版本 | 适用模型 | 电子物料 | 连接方式 |
|---|---|---|---|
| A5 四层 | [两板 PCBA](../mechanical/PCB-A5/) · [KiCad](../pcb/A5/) | [主板与尾板 BOM](A5/BOM.csv) | [六芯板间线和独立接头](A5/Harness.csv) |
| A4 直连试装 | [两板 PCBA](../mechanical/PCB-A4/) · [KiCad](../pcb/A4/) | [主板与后板 BOM](A4/BOM.csv) | J4、J5 直接接原厂插头，按 [A4 线表](A4/Harness.csv) 核对长度 |
| A2 | [Float35.step](../mechanical/Float35.step) · [Float35.glb](../mechanical/Float35.glb) | [主板与后板 BOM](A2/BOM.csv) | 原厂插头仅试位，无法直接插入 J4/J5。H01 按[实际开放槽线表](../mechanical/Checks/H01.csv) |
| A3 试装 | [三板 PCBA](../mechanical/PCB-A3/) | [主板、后板与 Sense BOM](A3/BOM.csv) | 两只原厂插头接 Sense，另配 8 根短线至主板，见[装配顺序](../mechanical/PCB-A3/Transfer.md) |

各版本择一。电子 BOM 展开整机表的 PCBA 项，按板名和位号共同识别器件。整机表 X01–X03 仅用于 A3，N01 只表示 NFC 空间预算。NFC 读卡前端和匹配电路未定。

## A5 位号与线束

[主板 236 位](../pcb/A5/Main/BOM.csv)和[尾板 12 位](../pcb/A5/Rear/BOM.csv)包含测试点和选配件。首装不贴项和原厂称重插头的针序见[装配说明](../pcb/A5/)。J2 两端同号直通。12 cm 按含两端插头估算，线身约 110 mm。来料时核对长度、拉耳、额定电流与针序，禁止按颜色接电。

## A4 位号与线束

- [主板 234 位](../pcb/A4/Main/BOM.csv) · [后板 10 位](../pcb/A4/Rear/BOM.csv) · [装配坐标与 1 脚方向](../pcb/A4/Assembly/pin1.csv)。共 244 个位号，其中 37 个为板载焊盘等不贴装项，14 个首装留空。晶振 Y1 尚未锁料。两只 MX1.25 插座须按实物确认。
- 省去 X01–X03。原厂插头与 H03、H04 原线保留，严禁按路径值剪线。每路按 [选配表](../pcb/A4/Assembly/Options.csv) 单独核实。R121–126、R131–136 与 R31、R32 首装均断开。
- [接线表](A4/Harness.csv)按 11 根单线和 2 束原厂线列出，末端坐标是装配坐标系中的线芯或线束中心。H05 每芯已计入共用路径和自身分岔，不能再加一遍干线。[分段明细](../pcb/A4/Assembly/wire_length.csv)供核对。试裁长度含修剪余量，先用样线确认。

## A3 位号与线束

- [主板 222 位](A3/Main.csv) · [后板 10 位](A3/Rear.csv) · [Sense 16 位](A3/Sense.csv) · [装配坐标与 1 脚方向](A3/pin1.csv)。分板表中的 X、Y 使用各板局部坐标。
- [19 根线的连接表](A3/Harness.csv)列出网络、线径、路径与试裁长度。[路径分段](A3/wire_length.csv)包含原厂线及 NTC 分岔的几何记录，不能把干线和分岔当成独立采购件相加。保留传感器原线。H03/H04 的试裁值仅针对转接板到主板的短线。
- [H01 固线点](A3/Retention.csv) · [转接板四处绝缘支承](A3/Standoffs.csv) · [针序与跳线备选表](A3/Options.csv)。针序表按每路两种假设列出，需实测后再选。

**首装检查**　A3 共 248 个位号，其中 41 个为不贴装项，14 个首装不贴。主板 R31、R32 保持断开，Sense 的 R11–R16 和 R21–R26 全部留空。先核实原厂插头锁扣、针序、桥型和激励上限。主板 Y1 尚未锁料，Sense 的 J4、J5 要用实物验证对插。候选料号和几何占位不能直接当作已批准的采购单。

# Float 35 物料清单

[整机 BOM](Float35.csv) · [CNC 原件](../mechanical/CNC/) · [整机模型](../mechanical/) · [装配图](../mechanical/View/Float35.png)

整机表按每台所需零件、总成和辅料分组。表内的 STEP 名称可在[装配索引](../mechanical/Checks/Float35.csv)查到对应单件。92 个命名项已各归入一行。模型把同一物料拆成多个实体的情况包括屏幕软排线、隔热膜与胶层、原厂线及护套。按总成计数，避免重复买料。

## 先选一个电子版本

| 版本 | 适用模型 | 电子物料 | 连接方式 |
|---|---|---|---|
| A2 | [Float35.step](../mechanical/Float35.step) · [Float35.glb](../mechanical/Float35.glb) | [主板与后板 BOM](A2/BOM.csv) | 原厂插头仅试位，无法直接插入 J4/J5。H01 按[实际开放槽线表](../mechanical/Checks/H01.csv) |
| A3 试装 | [三板 PCBA](../mechanical/PCB-A3/) | [主板、后板与 Sense BOM](A3/BOM.csv) | 两只原厂插头接 Sense，另配 8 根短线至主板，见[装配顺序](../mechanical/PCB-A3/Transfer.md) |

两版择一。电子 BOM 展开整机表的 PCBA 项，按板名和位号共同识别器件。整机表 X01–X03 仅用于 A3，N01 只表示 NFC 空间预算。NFC 读卡前端和匹配电路未定。

## A3 位号与线束

- [主板 222 位](A3/Main.csv) · [后板 10 位](A3/Rear.csv) · [Sense 16 位](A3/Sense.csv) · [装配坐标与 1 脚方向](A3/pin1.csv)。分板表中的 X、Y 使用各板局部坐标。
- [19 根线的连接表](A3/Harness.csv)列出网络、线径、路径与试裁长度。[路径分段](A3/wire_length.csv)包含原厂线及 NTC 分岔的几何记录，不能把干线和分岔当成独立采购件相加。保留传感器原线。H03/H04 的试裁值仅针对转接板到主板的短线。
- [H01 固线点](A3/Retention.csv) · [转接板四处绝缘支承](A3/Standoffs.csv) · [针序与跳线备选表](A3/Options.csv)。针序表按每路两种假设列出，需实测后再选。

**首装检查**　A3 共 248 个位号，其中 41 个为不贴装项，14 个首装不贴。主板 R31、R32 保持断开，Sense 的 R11–R16 和 R21–R26 全部留空。先核实原厂插头锁扣、针序、桥型和激励上限。主板 Y1 尚未锁料，Sense 的 J4、J5 要用实物验证对插。候选料号和几何占位不能直接当作已批准的采购单。

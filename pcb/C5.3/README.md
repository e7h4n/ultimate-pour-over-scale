# Float 35 · C5.8 主板试装版

**主板已布通，仍需首件验证。** 见[打样前检查](Assembly/C5.8.md)。 保留 C5.3 目录，结构试装为 C5.8，主板和后板图签为 A5-R4E-C5.8。先用现有 MINI 验证天线和实际包装，再确认主板匹配、安全供电、壳外预装和封胶条件。

[PCB](Main/Main.kicad_pcb) · [原理图](View/Main.pdf) · [布局坐标](Main/layout.json) · [线束](../../bom/C5.3/Harness.csv) · [底面装配图](Assembly/Main-P4.svg) · [结构与试装](../../mechanical/README.md)

![底面视图，J4 和 J5 位于右侧](View/Main-PCBA-Bottom.png)

## C5.8 接头与试装

- 扬声器 J7 后移 1.00 mm，调整 U18、C22、C23、C70 并局部重布线。H06 用无侧耳 SHR-02V-S 样件，与 XY 板座先验证插合。J3 改尼龙避让。见[插头路径](Checks/Connector-fit.txt)。后板仅同步原点、版本及贴片清单，SW1 另购手焊。
- H01 的主板 J2 和后板 J2 同时换为 Hirose [DF52-6S-0.8H(21)](https://www.lcsc.com/product-detail/C720038.html)，配 DF52-6P-0.8C。主板底视向右移 3.00 mm。两板都要使用新版，逐针检查 1 对 1。H05 仍用 Molex 78171-0002。
- H08 改用 [DF58-2P-1.2V(21)](https://www.lcsc.com/product-detail/C597951.html)，配 DF58-2S-1.2C。Q1 俯视向右移 0.30 mm。核实 J9 锁片的操作空间、两芯天线阻抗和读距。两类接头按 Hirose 推荐焊盘设置，三维仅为包络。装机前复查 JLC 零角、压接件与实际料带。
- 本次不移动 J1、不改变屏幕排线长度，不改变 U 槽板框。保留铝框外形，内侧前耳后移，整体入壳和内部固定见[结构试装](../../mechanical/README.md)。新版本的报价需重新核算。
- [后板原理图](View/Rear.pdf) · [后板 Gerber](Production/Float35-C5.3-Rear-Gerber.zip) · [后板 BOM](Production/C5.3-Rear-JLC-BOM.csv) · [后板 CPL](Production/C5.3-Rear-JLC-CPL.csv) · [后板 DRC](Checks/Rear-DRC.json) · [后板 ERC](Checks/Rear-ERC.json)。SW1 单独装配。

## 交给板厂复核的文件

| 文件 | 用途 |
|---|---|
| [Gerber 与钻孔](Production/Float35-C5.3-Main-Gerber.zip) | 87 × 32.5 × 1.60 mm，四层，前缘 1.40 mm 开放槽 |
| [BOM](Production/C5.3-JLC-BOM.csv) · [CPL](Production/C5.3-JLC-CPL.csv) | 48 种，底面 198 位，顶面 0 位 |
| [用量](Production/Main-C5.3-BOM-detail.csv) · [旧版差额](NFC/price-delta.csv) | 单片和 5 片，连接线与天线另计 |
| [方向](Production/Main-Orientation.csv) · [非贴片位](Production/Main-Exclusions.csv) | 核对实物 Pin 1、焊盘与板厂零角 |
| [首件清单](Assembly/first-article.csv) · [测量记录](Assembly/unpowered.csv) | 试装、上电和带载测试 |

两板 CPL 与钻孔均使用左下角原点。主板坐标为 x 和 32.50 − y，后板为 x 和 16.60 − y。layout.json 和 Pins.csv 使用俯视左上角原点，Y 向前缘增加。贴片方向沿用项目约定，必须在板厂预览核 J1、J3、J4/J5、J7、J9、U1、U3、U16 和 Y2。C6 天线段伸出板边约 4.85 mm，确认夹具和拼板边。L1、L2 用同一 SWPA4020S2R2MT 料，局部焊盘命名不同。

## 验证与未决项

- KiCad 9.0.9 [ERC](Checks/Main-ERC.json) 与 [DRC](Checks/Main-DRC.json) 均为 0，未连接 0，原理图差异 0。未改项目限值。实际底面锡膏位、坐标和采购清单一一对应。587 个过孔，钻孔到焊盘外接矩形最小距离 0.100 mm。板厂还需确认阻焊、盖孔、最小环宽和钢网。
- [走线记录](Checks/Main-routing.txt)中四根 DSI 表层线总长差 0.004193 mm，每根两过孔。尚未验证差分阻抗与回流连续性。USB 全速链路从 J2 经 R141/R142 至 U1 的平面铜长 D+ 约 62.92 mm、D− 约 103.65 mm，各 4 和 8 个过孔。两线不等长，需做信号完整性复核、正反插和持续传输验证。
- 旧版 C5.6 [KiPI 直流估算](Checks/Main-DC.txt)按独立负载计算。VBUS 合计 1 A 时到 D1 约 36.2 mV，CELL 1 A 到 Q3 约 18.4 mV。Q4 至 P4 的 V33 与地回路在 0.8 A 下约 61.5 mV。U16 单独加载 240 mA 时供电端最差约 11.2 mV。计算未计接触电阻和电池内阻，简化瞬态仅用于选取实测工况。
- J3.1 红 BAT+、J3.2 黑 GND。上电前复核保护板输出、插头方向及峰值电流，J3 标称 1 A。J4/J5 已直连，电阻测量确认桥路对角关系，方向再用砝码确认。J1 的 ELVDD/ELVSS 已直连，断电插拔。
- [壳外预装](../../mechanical/README.md)与[排线剖面](View/Main-FPC.svg)给出实际坐标和几何假设。U16 取代外置 MINI，DF58 J9 接 H08，详见[天线、漏电和匹配](NFC/README.md)。旧固件 GPIO9 不再能断 NFC 供电，本次未改动运行固件。重点实测低电量、切换 USB、RF 发射时的掉压、待机漏电、读距及双路零漂。

## 复核命令

从本目录运行。板图、原理图、layout.json 和 Main/Parts.csv 是主板输入。旧版布板生成器、ports.py 与 step.py 针对历史版本，请勿用其覆盖当前设计。

- KiCad 9 的 Python 环境及 rsvg-convert 下运行 `python3 src/export_c53_factory.py`，和 `python3 src/export_rear.py` 重绘两板生产文件，再运行 `python3 src/verify_main.py` 核对主板接线和锡膏位并刷新 GPIO 表。
- 用 `python3 src/nfc_match.py` 复算匹配。直流仿真用 KiPI 67374309 和 `python3 src/sim_c53.py`。
- 用 CadQuery 2.6.1 环境依次运行 src/connector_bodies.py、src/preassembly.py、src/fit_guides.py、src/h01.py 和 src/assembly_glb.py。保留 Git 历史，预装脚本从 7c76ede 读取铝框与尼龙件，键帽校验基准为 3b39bfb，GLB 从 c7129dd 读取共用节点。
- 同环境安装 python-fcl、SciPy、trimesh 和 rtree。运行 src/check_c53_3d_collision.py 做静态检查，运行 src/check_connectors.py 复核插头路径。用 src/check_drop.py、src/check_seats.py、src/check_alignment.py 分别复核[装入过程](Checks/Module-fit.txt)、[落座和工具](Checks/Seats.txt)、[偏移试装](Checks/Alignment.txt)。先通过实物干装和电气首件测试，再决定玻璃与中框的粘接工艺。铝框前端不点胶。

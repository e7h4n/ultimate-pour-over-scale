# Float 35 A5 四层主板电气复核

本轮评审以 [11d7071](https://github.com/e7h4n/ultimate-pour-over-scale/tree/11d7071553000774a2d6bcbc26df1caadf620773/pcb/A5) 为起点。R2 仅用于标注此次电气修订，原理图、尾板、板框和接插件针序不变。当前主板文件的 SHA-256 以 [INPUTS.sha256](INPUTS.sha256) 为准。

**建议保留四层和本轮布局。** [核对记录](data/checks.txt)覆盖 37 个直流场景、两组 SDIO、USB 与称重输入耦合、模拟滤波及阻抗截面。各项数值均为模型结果。尚无样机测量数据。

## 1　P4X 供电

B 面 C12 至封装引出区改用 0.52 mm 线宽并加局部铜皮，调整 C51、C74、R57 和 R58。按实际铜形向内收缩 0.254 mm 后，从 L2.2 到本地坐标 (46.56, 20.51) 仍有连续路径。此检查止于封装扇入区，不能推断每个焊盘引出都达到 0.508 mm。

| 独立工况 | 原板 | 修订后 |
|---|---:|---:|
| 20 °C，KiPI，25 µm 网格上限，最远脚 | 66.36 mV | 25.93 mV |
| 同工况 HP 铜损 | 47.96 mW | 15.95 mW |
| kicad-irdrop，12.5 µm 网格 | 65.95 mV | 26.39 mV |
| 60 °C、孔铜 15 µm，KiPI，45 µm | 77.02 mV | 30.29 mV |

以上均从 L2.2 向 U1 的 26、54、76、91 脚各给 0.25 A，默认孔铜 20 µm。25 µm 表示网格最大边长设置。只统计正向铜路，真实芯片各脚分流、稳压器动态和供电瞬态仍未知。四个单位电流激励的传递电阻矩阵满足互易和叠加，16 项均改善。四个无网络的图形不参与求解。

地单独求解。核心 1 A 回流模型的最大电位差 5.13 → 5.20 mV，略升 0.075 mV。USB 0.5 A 回流 1.19 → 1.09 mV。独立 V33 合计 1 A 模型到最远 P4X 脚约 66.63 mV，基本不变。桥与 ADC 合计约 22.9 mA 时，AV3 路径约 0.166 mV。各路径的电流和参考点不同，不能直接叠加。[回流导致的桥激励误差](data/ground.csv)是比值增益估计，不能视作输入端噪声。

## 2　称重准确性和速度

- R82、R83、C101、C102、C103 改到 F 面，USB 线保持原位。两条 U13 引脚至串阻的信号路径都是 1.649 mm 平面铜加 1 个过孔。以 J2 一侧的 USB_DP、USB_DM 和 INP1、INN1、P1、N1 作同层铜边检查，最小间距由 0.115 增至 2.067 mm。[间距](data/clearance.csv)不代表所有空间方向的绝缘距离。
- 新旧板用同一四层有限体积静电模型重算，细网格 127.2 万单元。0 至 3.3 V、8 ns、零偏斜反向等幅翻转，桥阻假设 350 Ω，电容串联 0.5 nH 和 0.05 Ω，ngspice 输入差模峰值约 137.85 → 1.62 nV。15 组配对计算方向一致。原版此前的简化地平面模型和本轮四层模型数值会有差异。电场模型包含板铜、焊盘和过孔，忽略连接器金属、线束、机壳、封装、感性耦合和主动器件。[边沿结果](data/edges.csv)不应换算成整秤精度。
- 100 Ω、100 nF 差模、两侧各 1 nF 保持原值。350 Ω 桥的外部模拟网络到 99% 约 0.255 ms，1 kΩ 桥约 0.555 ms。此时间不含机械、ADS1232 转换、数字滤波和显示。见[阶跃](data/bridge_step.csv)与[交流扫描](data/bridge_ac.csv)。
- [线阻温漂扫描](data/drift.csv)使用 113.19 和 129.42 mm 的单程引线估值、固定接触电阻 30 mΩ、铜温度系数 0.00393/K。350 Ω、1 kg 标定后铜路升温 20 °C，38 AWG 估计读数偏低约 0.12 至 0.13 g，32 AWG 约 0.03 至 0.04 g。原配线规、接触电阻温漂、桥阻和实际温场未知。保留原线，先核实线阻，再按针序确定 A 或 B，禁止同时贴两组。

## 3　两组 SDIO 与差分线

R63 移到 (29.94, 24.29) mm，时钟串阻均保留 22 Ω。调整 TF 总线、C6 总线和邻近的 N_SCL 走线。主板 3,449 个线段、614 个过孔，比原版净增 1 个过孔。两板共 633 个过孔，钻孔与阻焊、钢网开窗没有重叠，最小图面间距 0.10 mm。

| 数据或 CMD 相对 CLK 的最大差值 | TF 卡 | C6 |
|---|---:|---:|
| 原板，含过孔高度 | 13.930 mm | 12.171 mm |
| 修订后，含过孔高度 | 0.500 mm | 0.627 mm |
| 修订后，再计时钟电阻焊盘中心距 | 1.027 mm | 0.795 mm |

[路径](data/routes.csv)取器件焊盘中心间的实际铜线最短路，不把上拉支线算入直达长度。三种口径均按 1.27 mm 目标复核。真实信号还受封装、过孔、阻抗和负载影响。

[时序扫描](data/sdio.csv)把[上拉支线](data/branches.csv)、10 kΩ 上拉和时钟串阻纳入单向无损传输线。线延迟假设 6 ps/mm，亚毫米分叉合并至接收端，保留直达总长度。以 1.65 V 为门限，在 2.5 ns 或 3.5 ns 窗口内测独立上升和下降沿的首次过门限时差。在 11 种假设和 1 组步长复核中，两组最大时差均下降。典型假设为 50 Ω 走线、35 Ω 驱动、6 pF 负载、1 ns 斜坡，TF 184.84 → 107.82 ps，C6 157.47 → 108.47 ps。

**过冲仍要实测。** 0.5 ns、3 pF、20 Ω 的快速工况下，模型峰值从原板 4.47 V 变为 4.54 V。保持边沿和负载，仅将输出阻抗假设改到 35 和 50 Ω，峰值降为 3.74、3.31 V。未建模 IO 钳位、实际输出曲线、封装、损耗与串扰。不能按这个数直接选串阻或断定超出绝对最大额定值。应从较弱驱动开始，检查收发两端波形和误码。

USB 和 DSI 的导线与过孔坐标未改变。代表性截面用 [atlc](data/atlc.csv) 和 [独立有限元](data/field_fem.csv) 分别求解。USB 约 85 至 86 Ω，DSI 约 92 至 93 Ω。外层介质由 80 µm 减至 70 µm 时，DSI 降到 87 至 89 Ω。维持设计叠层，索取板厂实际压合参数与阻抗条记录。U1.53 出口的 DBG_DP 仍有约 0.144 mm 参考地缺口。直线截面不涵盖连接器、整线束、过孔和眼图。

## 4　复查与复跑

工程包内的 Electrical 目录附带原始仿真数据。Git 工作树保留脚本和小型结果表。下载包在 Electrical 目录运行 `python scripts/check.py` 可复查原始数据，依赖 NumPy、Shapely。全量复跑从仓库或下载包根目录执行下列命令，输出目录必须尚未创建。

```sh
bash pcb/A5/Electrical/scripts/replay.sh "$PWD" ../a5-review-run
```

使用 Python 3.12、[依赖清单](requirements.txt)、KiCad 9.0.9 与对应 pcbnew、ngspice 42、atlc 4.6.1。传入 KC、KPY、KPI、PY 可分别指定 KiCad CLI、带 pcbnew 及 kicad-irdrop 的 Python、带 KiPI 的 Python 和其余脚本环境。复跑需要能从相应环境导入两个求解器。在下载包内复用已校验的历史数据，在 Git 仓库内从本地提交 11d7071 读取基准 PCB。原理图和板图可按[重建说明](../README.md)独立重建，重建会生成不同的 UUID。

## 软件与供方文件

- [KiPI 1.0.3](https://github.com/drewsum/KiPI/tree/673743097c83d60bf50ef52761ab4f0bcdb4ba03) 与 [kicad-irdrop 0.1.0](https://github.com/firedanceio/kicad-irdrop/tree/f1dc4b63ee128876d9d0b257dada8aa996031322) 直接读取 KiCad 板图。
- [ngspice](https://ngspice.sourceforge.io/) 计算电路，[atlc](https://atlc.sourceforge.net/) 计算传输线截面。[scikit-fem](https://scikit-fem.readthedocs.io/) 与 [PyAMG](https://pyamg.readthedocs.io/) 分别用于编写独立截面复核和局部三维静电模型。
- [乐鑫 PCB 指南](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32p4/pcb-layout-design-esp32p4.html) 核心供电、USB、SDIO、MIPI。[原理图指南](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32p4/schematic-checklist-esp32p4.html) 说明 v3.x 供电控制和装配要求。[P4 数据表](https://www.espressif.com/sites/default/files/documentation/esp32-p4_datasheet_en.pdf) 表 5-2 规定工作条件。
- [TI ADS1232 SBAS350H](https://www.ti.com/lit/ds/symlink/ads1232.pdf) 表 6-4、图 7-8 以及第 8.2 节分别说明噪声、稳定时间和参考端滤波匹配。[TI BQ24074](https://www.ti.com/lit/ds/symlink/bq24074.pdf) 参见电池路径压降。
- 查阅了 [HyperLynx DC Drop](https://www.siemens.com/en-us/products/pcb/hyperlynx/power-integrity/hyperlynx-dc-drop/)、[SIwave](https://ansys.synopsys.com/products/electronics/ansys-siwave)、[Sigrity PowerDC](https://resources.pcb.cadence.com/datasheets/sigrity-powerdc) 的公开资料。本次没有调用这三套商业软件。

## Recap

四层保留。核心供电压降、第一路称重输入隔离和两组 SDIO 到达时间差均有改善。<br>
投板前优先核实原配称重线、桥阻和板厂叠层。首件按[实测清单](../Assembly/first-article.csv)验证精度、速度、过冲及 USB 刷机。

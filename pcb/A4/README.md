# Float 35 · PCB A4

**两只原厂称重插头直连主板 J4、J5。** 从 A3 的三块板改成主板和 USB-C 后板两块，去掉 Sense 转接板、支柱及 8 根跳线。后板、铝框、尼龙中框、主板外形和安装孔沿用原设计。当前用于设计复核和无电试装，未放行制造。

[装配图与 1∶1 纸样](View/Float35-A4.pdf)　[底面三维装配](../../mechanical/PCB-A4/Service.glb)　[PCBA STEP](../../mechanical/PCB-A4/PCBA.step)　[线束中心线 STEP](../../mechanical/PCB-A4/Harness-datums.step)

![底面示意](View/Overview.png)

## 工程入口

[两板物料表](../../bom/A4/BOM.csv) · [接线与试裁](../../bom/A4/Harness.csv) · [整机与模型](../../mechanical/PCB-A4/) · [固件适配差异](../../docs/board.md#float-35-a4)

| 文件 | 规格 | 电路 | 装配面 |
|---|---|---|---|
| [Main](Main/Main.kicad_pro) | 87 × 32.5 × 1.6 mm，8 层 | [原理图](View/Main.pdf) · [BOM](Main/BOM.csv) | [B 面](View/Main-bottom.png) · [F 面](View/Main-top.png) |
| [Rear](Rear/Rear.kicad_pro) | 24.8 × 16.6 × 1.6 mm，4 层 | [原理图](View/Rear.pdf) · [BOM](Rear/BOM.csv) | [B 面](View/Rear-bottom.png) · [F 面](View/Rear-top.png) |

克隆仓库后分别打开两个 KiCad 工程，随附符号、封装和本地 STEP。后板保留原 A3 丝印与源文件。底面图以立柱端在上、电池在左为准。装配坐标单位为 mm，主板局部坐标 u、v 对应 X = u − 37.4，Y = −105.3 − v。KiCad 原点另偏移 (60, 60)。底面预览模型旋转过，工程坐标以 STEP 和 [装配定位表](Assembly/pin1.csv) 为准。

## 装配与选配

- 右边 J4、J5 候选 MX1.25-4P，入口朝 −X，Pin 1 朝 −Y。口部中心 X −37.65，Y 分别 −114.70、−126.70，Z 13.95。两只插头按 6.55 × 7.60 × 4.00 mm 外形估算，未取得原厂配合图。线束颜色只帮助看图。
- H03、H04 原插头和原线均保留，按原模型 113.19、129.42 mm 中心线布置，不能按这两个数字裁线。H01 四芯从后板沿原开放槽走，Main.J2 的 1、2、3、4 脚依次接 Rear.J2 的 4、3、2、1 脚。H06 喇叭双线从主板左侧接入，保持 BTL 浮地。详见 [长度及余量](Assembly/wire_length.csv) 和 [中心线](Assembly/centers.csv)。
- 两片 ADS1232 靠近插座。R121–R126、R131–R136 默认不贴、不印锡膏。R31、R32 也保持断开。先断电拆下原厂插头，核对座型、锁扣、方向和桥型，分路记录 [六组阻值](Assembly/unpowered.csv)。电阻测量无法独立判定极性和允许激励，须核实原厂针序、激励及受力极性。
- [候选映射](Assembly/Options.csv) 仅覆盖两种假设。A 依次为 E+、E−、S+、S−，选每组的 1、2、4、6。B 依次为 E+、S+、E−、S−，选 1、3、5、6。两路分别确认，每组只能选一种，其他针序需改图。NT1–4 为板端参考电压取样，未补偿插头和原厂线的压降。
- [插头拆卸](Checks/plug-removal.csv) 先拆底板和脚垫，松开线束并解锁，再沿 −X 退出 5.3，朝开放底面移动 2，再沿 −X 退至总行程 6.5 后移出。两只插头直退 6.25 时模型均触及中框。未实测锁扣脱开所需行程，遇阻立即停止，禁止拉线拔插。

## 复核结果与边界

[30 项复核摘要](Checks/summary.csv) · [主板 DRC](Checks/Main.drc) · [后板 DRC](Checks/Rear.drc) · [物理回读](Checks/physical.csv) · [固件](Firmware/README.md)

- 两板共 244 个位号，ERC、DRC、未连接和原理图一致性均无报错或警告。核对了 842 个物理焊盘、2,242 段走线、671 个过孔。P4、C6、两片 ADS1232 的引脚网络沿用前版，C6 移至电池侧，SDIO 最大相对时钟长度差 0.205 mm。几何长度包含估算换层长度，未做阻抗场解、时序和 EMI 实测。Flash 仍需复核原设计时序。[总线](Checks/bus.csv) · [参考平面](Checks/plane.csv)
- 490 个板件装入姿态未发现有体积的碰撞。线束模型按管径检查，连接端预期接触除外。拆下底板和脚垫后，988 个插头分段退出姿态的最小间隙 0.25 mm。扫掠只包含插头刚体，未模拟真实卡扣、工具、尾线变形与公差。按原 Float 35 柔度模型、两种约束、0/4/8 g 附加质量及七个加载位置和重量组合估算，线束到底板最小间隙 0.604 mm。模型未重新称量实物。[扫掠](Checks/insertion.csv) · [线束](Checks/wires.csv) · [载荷](Checks/loaded.csv)
- ngspice 按 3.3 V、350/1000 Ω、2 mV/V 的假设完成 16 组接法仿真。中间两针选错时空载约 −1.10 V，远超示例增益 128 的输入范围。432 组线阻扫描用于观察趋势，未包含全部共享电源面压降。[仿真](Sim/pin-tests.csv) · [温漂](Sim/wire-budget.csv)
- **投板前**需复核实物插头、板边加工、堆叠、受载余量和射频。主板有 36 个过孔中心落在焊盘内，L4.1 邻近孔另有阻焊开窗重叠风险，应确认填孔盖铜方案和费用。C6 天线外伸区到 H02.3 的模型间距约 2.34 mm，需带电池及铝框实测无线性能。未验证整机供电、射频、称重精度、真实插拔或样机装配。[阻焊](Checks/mask-risk.csv) · [射频](Checks/radio.csv)

C6 模组的焊盘基准保留 [KiCad 库许可和电子设计例外](src/C6-LICENSE.md)。配套面板驱动的来源和许可见仓库 [NOTICE](../../NOTICE) 与 [LICENSE](../../LICENSE)。

## 复现

已有工程可直接查看。若需重新生成，请在仓库副本的 `pcb/A4` 下运行，会覆盖对应工程和检查文件。使用 Linux、Python 3.12 与 requirements.txt、支持 C++17 的 g++、ngspice 42、KiCad CLI 9.0.9。填铜及板文件回读使用另装的 KiCad 7.0.11 pcbnew Python。KC 指定 CLI，KPYTHON 指向可导入 pcbnew 的 Python，KEYS 可指定其模块目录。图纸依赖 fontconfig 和 Noto Sans CJK SC。

- 运行 `bash src/recheck.sh` 核对已有电路、针序、总线及固件宿主机测试。运行 `bash src/rebuild.sh` 从源代码重排主板并执行上述检查。后板为固定输入。
- 机械复算依次运行 `python src/loom.py`、`python src/interface.py`、`python src/loads.py`、`python src/sweep.py`、`python src/step.py`、`python src/service.py`、`bash src/render.sh` 和 `python src/accept.py`。复算读取仓库内的 `mechanical/Parts`、`mechanical/Checks` 等结构基准文件。STEP 和装配 GLB 输出到 `mechanical/PCB-A4`，线束数据在 `pcb/A4/Assembly`。

## Recap

A4 两路称重线直插主板，保留独立的 USB-C 后板。
电路与模型复核已通过。先做无电试装，再核对插头、射频和制板工艺。

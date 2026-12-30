# A5 R3 · 接线与验证

## 上电前

- **称重**　J4、J5 各接一组原厂 4P 插头。保持 R31、R32、R121–126 和 R131–136 开路。记录[断电电阻矩阵](Assembly/unpowered.csv)，核实厂家针序、激励额定值、桥型和极性后再选择[桥路焊位](Assembly/Options.csv)。禁止靠通电试错确定针序。
- **供电**　J3 接保护电池包，核对 BAT、PACK_TS、GND、温度曲线和限流。SW1 使能 U16，VAON 供 C6 和触控。C6 GPIO1 控制 U9，P4X GPIO33 的 OFF_OK 送至 C6 GPIO14。J1.9 直达 C6 GPIO0。验证 J1.11、U18 和 Q2 在 P4X 断电时无反灌，触摸可唤醒。
- **后板**　J2 两端 1–6 脚依次为 GND、VBUS、GND、USB_DP、USB_DM、KEY_N。CC1 和 CC2 在后板各接 5.1 kΩ。Type-C 接 P4X USB Serial/JTAG，核验正反插、BOOT、RESET 和工程模式刷写。C6 用独立 UART0 下载点。
- **外设**　J6 接梁温 NTC。J7 是浮地 BTL 扬声器输出，两个引脚均禁止接地。J9 接 PN7160 MINI，H07 为 Molex 15134-0602 反序线，J9.1 接 MINI.6。依[线表](../../bom/A5-R3/Harness.csv)测通断，再做[读头供电与读距测试](NFC/README.md)。

[针脚方向](Assembly/pin1.csv) · [P4X GPIO](Firmware/P4-GPIO.csv) · [C6 引脚](Firmware/C6-Pins.csv) · [测试点](Firmware/Probe.csv) · [首件检查表](Assembly/first-article.csv)

## 电气边界

以下为模型结果。整机精度、响应时间和续航需在实机测量。

- 两路 ADS1232 输入使用 100 Ω 配对电阻、100 nF 差模和 1 nF 共模电容。桥阻取 350 Ω 和 1 kΩ 时，[外部 RC 的 99.9% 建立时间](Electrical/data/bridge_step.csv)约 0.382 和 0.833 ms。80 SPS 采样间隔 12.5 ms。按[回流差](Electrical/data/return_error.csv)优先比较电池、USB 充电和持续数据传输下的零点、噪声与砝码误差。
- [正端压降](Electrical/data/supply.csv)按 20 °C 板铜求解。U9 各支路合计 674 mA 时到 P4X 约 64.55 mV。U17 到 J9.2 在 300 mA 时约 3.68 mV。按[电缆假设](Electrical/data/reader-cable.csv)，最小稳态余量约 76 mV。实测低电量启动和负载阶跃，观察 SYS 与线尾电压。3.7 V 时 R6、R7 合计约 62.28 µA，整机待机还要计入各有源器件。
- TF 用槽 0，C6 用槽 1，均为四位。[总线仿真](Electrical/data/sdio.csv)在快边沿、低驱动阻抗假设下可出现 −1.24 至 4.54 V 的过冲。首件用示波器检查初始化、双向读写与并发传输，核实叠层和控阻。
- [物理检查](Checks/physical.csv)覆盖层数、引脚、线段、过孔和螺丝区域。[开窗与钻孔](Checks/plots.csv)和[散热焊盘图](View/Thermal.svg)供板厂复核。制板前仍需确认最小孔径、过孔盖油、封装和公差。

## 复算

在工程副本的本目录运行。重建会覆盖 KiCad 工程和生成表。

1. 每板的 `layout.json` 与 `Copper.csv` 定义器件、引脚和走线。运行 `bash src/rebuild.sh` 生成主板和后板，并做 ERC、DRC、网表、连接器和出图检查。需要 KiCad 9、ezdxf、C 编译器。KC 指向 kicad-cli，KPYTHON 提供 pcbnew，PLOT_PYTHON 提供 gerbonara、NumPy 和 Shapely。
2. `python Electrical/scripts/audit.py` 读取当前板、BOM 和保留的计算结果，核对电源、关键走线、读头线序与 73 条 NDEF 映射。[关键网络摘要](Electrical/data/critical.csv)记录 27 条网络的层、坐标和宽度指纹。修改这些走线后要复核电气影响再更新摘要。
3. `bash Electrical/run.sh` 重新提取实际铜层，运行直流、模拟前端、总线和读头电源分析。KPY 需提供 pcbnew、KiPI 1.0.3 和 kicad-irdrop 0.1.0。PY 需提供 NumPy、SciPy、Shapely、PyAMG 和 NetworkX。PATH 需含 ngspice 42。临时网格和日志留在本地。

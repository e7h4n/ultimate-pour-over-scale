# A5 R3 · 接线与验证

## 制板与贴装

两板均用四层 FR-4，板厚 1.6 mm，外铜 1 oz、内铜 0.5 oz，绿油白字，OSP，普通塞油。水平沉铜工艺线不指定。以下尺寸单位为 mm。

| 单板 | 外形 | 贯通过孔 | 孔径 | 过孔外径 | 最小单侧焊环 |
|---|---|---:|---:|---|---:|
| [主板](Main/Main.kicad_pro) | 87 × 32.5 | 683 | 0.30 | 0.43、0.44、0.45 | 0.065 |
| [后板](Rear/Rear.kicad_pro) | 24.8 × 16.6 | 19 | 0.30 | 0.50 | 0.10 |

主板 676 个过孔外径为 0.45 mm，4 个为 0.44 mm，3 个为 0.43 mm。**主板 DRC 按 0.065 mm 最小焊环检查。** 投板前请板厂复核钻偏、孔铜、焊环及散热焊盘下塞油的平整度。核对实际叠层、USB 和 DSI 控阻后，再确认生产稿。

- **首批计划**　主板制板 5 块，选 2 块双面贴装。每块正面 72 件、背面 142 件，共 214 件。J3 单独备料，两次回流后尽快手焊，余下裸板密封保存。后板按 5 块裸板核算。
- **贴装资料**　[采购表](../../bom/A5-R3/BOM.csv)含首装不贴位、测试点及网络短接点。[针脚坐标](Assembly/pin1.csv)采用整机坐标。工厂贴片需另核对物料、位号、坐标原点、旋转和正反面。
- **工艺边**　工程保留单板。报价时按主板上下各预留 19 mm、外框 87 × 70.5 mm 估算。工厂需复核夹持、定位、天线净空和分板方式。

## 上电前

- **称重**　J4、J5 各接一组原厂 4P 插头。保持 R31、R32、R121–126 和 R131–136 开路。记录[断电电阻矩阵](Assembly/unpowered.csv)，核实厂家针序、激励额定值、桥型和极性后再选择[桥路焊位](Assembly/Options.csv)。禁止靠通电试错确定针序。
- **供电**　J3 接保护电池包，核对 BAT、PACK_TS、GND、温度曲线和限流。SW1 使能 U16，VAON 供 C6 和触控。C6 GPIO1 控制 U9，P4X GPIO33 的 OFF_OK 送至 C6 GPIO14。J1.9 直达 C6 GPIO0。验证 J1.11、U18 和 Q2 在 P4X 断电时无反灌，触摸可唤醒。
- **后板**　J2 两端 1–6 脚依次为 GND、VBUS、GND、USB_DP、USB_DM、KEY_N。CC1 和 CC2 在后板各接 5.1 kΩ。Type-C 接 P4X USB Serial/JTAG，核验正反插、BOOT、RESET 和工程模式刷写。C6 用独立 UART0 下载点。
- **外设**　J6 接梁温 NTC。J7 是浮地 BTL 扬声器输出，两个引脚均禁止接地。J9 接 PN7160 MINI，H07 为 Molex 15134-0602 反序线，J9.1 接 MINI.6。依[线表](../../bom/A5-R3/Harness.csv)测通断，再做[读头供电与读距测试](NFC/README.md)。

[针脚方向](Assembly/pin1.csv) · [P4X GPIO](Firmware/P4-GPIO.csv) · [C6 引脚](Firmware/C6-Pins.csv) · [测试点](Firmware/Probe.csv) · [首件检查表](Assembly/first-article.csv)

## 电气边界

以下数值来自模型。整机精度、响应时间和续航需在实机测量。

- **称重**　两路 ADS1232 各用 100 Ω 配对电阻、100 nF 差模和 1 nF 共模电容。桥阻取 350 Ω 和 1 kΩ 时，[外部 RC 的 99.9% 建立时间](Electrical/data/bridge_step.csv)分别约 0.382 和 0.833 ms。80 SPS 采样间隔为 12.5 ms。[输入铜阻](Electrical/data/adc_inputs.csv)、[同层间距](Electrical/data/adc_spacing.csv)、[接头至选配位铜阻](Electrical/data/socket.csv)和[磁珠两侧铜阻](Electrical/data/bead.csv)可用于定位实测差异。
- **回流**　[七组负载](Electrical/data/return_error.csv)中，USB 传输工况下 E− 与 REFN 的最大地电位差约 14.27 µV。[快速边沿耦合](Electrical/data/edges.csv)的最大差模峰值约 9.68 nV。这两项不能直接换算成克数。先核对[两种桥接假设](Electrical/data/loaded-bridge.csv)，再比较电池、充电和 USB 传输下的零点、噪声及砝码误差。
- **供电**　[主板正端压降](Electrical/data/supply.csv)模型中，HP 在 60 °C、1 A 下到 P4X 最远端为 29.85 mV。20 °C 时，U9 各支路合计 674 mA，到 P4X 约 61.75 mV。U17 到 J9.2 在 300 mA 时约 3.14 mV。按[线束假设](Electrical/data/reader-cable.csv)估算，读头最小稳态余量约 76 mV。[后板](Electrical/data/rear.csv)在 0.5 A 下三段铜阻压降合计约 6.93 mV，另需计入连接器、保险丝和线材。
- **数字信号**　TF 用槽 0，C6 用槽 1，均为四位。[288 组 SDIO 仿真](Electrical/data/sdio.csv)各有一次阈值穿越。理想快边沿、低驱动阻抗下可达 −1.24 至 4.54 V。模型未完整计入芯片钳位。首件用示波器检查初始化、双向读写与并发传输。

## 复算

在工程副本的本目录运行。重建会覆盖 KiCad 工程和生成表。

1. 每块板的 `layout.json` 与 `Copper.csv` 定义器件、引脚和走线。`bash src/rebuild.sh` 重建两板并检查 ERC、DRC、网表、[实际铜层](Checks/physical.csv)、[开窗与钻孔](Checks/plots.csv)、[丝印](Checks/legend.csv)和[散热焊盘](View/Thermal.svg)。脚本还会回读[两路称重](Checks/symmetry.csv)、[第二路阵列](Checks/ch2.csv)、[全板对齐](Checks/alignment.csv)与 24 个探针坐标。需要 KiCad 9、ezdxf、C 编译器。KC 指向 kicad-cli，KPYTHON 提供 pcbnew，PLOT_PYTHON 提供 Gerbonara、NumPy 和 Shapely。
2. `python3 Electrical/scripts/audit.py` 核对当前工程、BOM、已保存的仿真数据、读头线序与 73 条 NDEF 映射。[关键网络摘要](Electrical/data/critical.csv)记录主板 27 条网络的层、坐标和宽度指纹。修改这些走线后先复核电气影响，再更新摘要。
3. `bash Electrical/run.sh` 重新提取实际铜层并计算两板压降、回流、模拟前端、总线和读头供电。KPY 需提供 pcbnew、KiPI 1.0.3 和 kicad-irdrop 0.1.0。PY 需提供 NumPy、SciPy、Shapely、PyAMG 和 NetworkX。PATH 需含 ngspice 42。
4. [装配复核](../../mechanical/README.md)包括板级 STEP、[接头配合](Checks/sensor-fit.csv)和线束。模型就绪后可用 `bash src/render.sh` 重新生成两板正反面图片。

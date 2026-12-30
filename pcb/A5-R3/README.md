# Float 35 · A5 R3 四层工程验证版

**本版可用于接线复核和台架试验，暂停投板。** 主板已分离常供和受控电源，读头、线束与豆袋标签已选型。当前没有 R3 实板测量。真实传感器、触摸屏、低电量启动和带金属层豆袋的结果会影响选型及布板。

[主板原理图](View/Main.pdf) · [尾板原理图](View/Rear.pdf) · [电气复核](Electrical/README.md) · [主板与尾板 BOM](../../bom/A5-R3/BOM.csv) · [NFC 试样清单](../../bom/A5-R3/NFC.csv) · [整机试装](../../mechanical/PCB-A5-R3/README.md) · [固件与测试](../../firmware/R3.md)

![主板背面，图中上侧 NFC 丝印下方为 J9](View/Main-B.png)

## 先验证读头与豆袋

| 位置 | 试样 | 原因 |
|---|---|---|
| 读头 | [ELECHOUSE PN7160 MINI V1 I²C](https://www.elechouse.com/product/pn7160-mini-v1-i2c/) | 3.3 V 逻辑，自带射频匹配和天线连接器 |
| 天线 | 随模块的 25 × 10 mm 小天线 | 100 mm 原厂线，装在尼龙中框内侧 |
| J9 | Molex 53261-0671 | 6 位 1.25 mm 卧贴 |
| H07 | [Molex 15134-0602](https://media.distrelec.com/Web/Downloads/_d/wg/15134-0602_eng_dwg.pdf) | 现成反序线，150 ± 8 mm |
| 豆袋 | [NFC Tag Shop 17230](https://www.nfc-tag-shop.de/en/NFC-sticker-PVC-On-Metal-20-mm-NTAG213-180-bytes-white-glossy/17230) | 20 mm NTAG213 抗金属贴，贴在铝膜袋外侧 |

标签侧选自带隔磁层的型号。读头侧先用厂配天线，预留 [Würth 364104](https://www.we-online.com/components/products/datasheet/364104.pdf) 对照试验。实测谐振及读距之前，不在读头上固定额外铁氧体。主板 J9、U17、L6 和外围已计入主板 BOM，避免重复采购。

**线束方向已按线厂图 B1 核对。** 主板 J9 从 1 到 6 依次是 GND、V_NFC、VEN、IRQ、SCL、SDA。读头白点为 1，顺序相反。必须断电按[六芯通断表](Checks/H07.csv)实测，尤其是主板 2 接读头 5，主板 1 接读头 6。H01 是尾部 Type-C 和开关的独立线束，两者不可互换。

U17 选 TPS610995DRVR，目标 3.6 V，满电时可直通。读头允许 3.3–5.5 V 输入。已重算[读头到线尾的电压预算](Electrical/data/reader-cable.csv)和[升压电流](Electrical/data/reader-boost.csv)。固件启动读头时先将 VEN 保持低约 20 ms，再拉高。实物必须在读头端检查纹波、电压跌落及启动。

空秤点击屏幕中央再松手，SYS 电压检查通过后扫描单个标签。读取 F35:01 至 F35:73 格式的标准英文 NDEF 文本，关闭读头，再显示对应的[本地风味素材](NFC/index.csv)。[写卡样例及限制](NFC/README.md)。主机已跑通 73 条消息、73 个不同画面、错误退出和主动取消。真实射频通信和读距仍待验证。

## 主板改动

| 主板部分 | R3 处理 |
|---|---|
| 供电 | SW1 控制 U16，VAON 常供 C6 和触控。C6 GPIO1 控制 U9 的 EN，关掉 P4X 和主电源 |
| 触摸 | J1.9 直达 C6 GPIO0，U18 隔离 I²C，Q2 将 GPIO22 变为高有效复位控制 |
| 正常关机 | P4X GPIO33 输出 OFF_OK，C6 GPIO14 接收，释放总线后再断电 |
| 读头 | U17 从 SYS 独立供电，GPIO21 使能，GPIO27 控制 VEN，GPIO26 读 IRQ |
| 待机 | U19 切断采样分压，R6 改为 470 kΩ，R7 改为 68 kΩ |
| 辅助 ADC | U12 单次轮询，移除 ALERT 的 R81、TP41。保留 J6 梁温探头 |
| 无线与记录 | 双四位总线，标准工程关闭 UART1 传输。待首板跑通再删 UART1 铜线 |
| 称重 | 保留两颗 ADS1232、原有输入滤波及原厂插头。固定标定角色，按重量起冲 |
| 维护 | 六芯 H01、Type-C 数据和充电、BOOT、RESET、C6 独立下载点、J3 电池 TS、J7 扬声器全保留 |

[主板正面](View/Main-F.png) · [尾板正面](View/Rear-F.png) · [尾板背面](View/Rear-B.png) · [线束表](../../bom/A5-R3/Harness.csv) · [P4X 引脚](Firmware/P4-GPIO.csv) · [C6 引脚](Firmware/C6-Pins.csv) · [测点](Firmware/Probe.csv)

## 可复查的证据

- KiCad 9.0.9 重新导出网表、检查 ERC、DRC、未连线、原理图与 PCB 一致性。两板均为零项。主板 257 个位号、866 个逻辑引脚，尾板 12 个位号、48 个逻辑引脚。[板级统计](Checks/physical.csv) · [193 项接线检查](Checks/ports.txt) · [Gerber 和钻孔回读](Checks/plots.csv)。
- 新旧版本 27 个关键网络的线段、层、宽度和过孔一致。U16 和 U17 的裸焊盘钢网开窗分别约 83.81% 和 87.50%。[七组开窗](Checks/thermal.csv) · [电源压降](Electrical/data/supply.csv) · [三维回读](Checks/step-readback.txt)。
- ESP-IDF 5.5.7 编译通过 P4X 组合版、P4X 原始采集版和 C6 版。[编译指纹](Checks/Firmware/build.csv) · [ADC 读数与故障](Checks/Firmware/unit.txt) · [P4X 关机条件](Checks/Firmware/power_P4.txt) · [C6 状态机](Checks/Firmware/power_C6.txt) · [读卡任务和画面](Checks/Firmware/reader.txt) · [SDIO 消息](Checks/Firmware/r3.txt)。
- 三组共 36,324 个正常输入回放，意外拒收为零。合成 0.1 g 阶跃的显示路径 P95 为 180–192 ms。模拟的 10 g/s 连续注水会产生约 0.63–0.64 g 的 P95 显示滞后，需拿真梁和砝码确认。没有实测精度、全机待机或 USB 合规结论。

## 先做的实物验证

1. **原厂两根称重梁和电池包。** 填写[无电测量表](Assembly/unpowered.csv)，每个 4P 插头 6 组阻值，确认厂家激励额定值、极性、桥型和量程。测阻只能帮助辨别线对。没有额定激励与实测方向之前，R121–126、R131–136 保持开路。J3 必须核对 P+、TS、P−、保护板与实际温度曲线。J6 单独接梁温探头。
2. **屏幕与控制电源。** R31、R32 保持开路。用实物确认 J1.11 与显示电源不互相反灌，GT9886 在显示断电时仍输出有效唤醒信号。固件暂按低有效、地址 0x5D。核对 U9 关闭后各路电压的放电时间，测整个休眠系统的电流和长按松手行为。
3. **读头、线束与壳体。** 核对小天线厚度、允许弯曲、绝缘支撑和量产公差。测电子负载阶跃及真读头启动，比较真实金属膜豆袋合盖前后的可读距离。3.45 V 扫描门限为试设。读头与数字总线工作时需对比两路称重零点和噪声。
4. **板厂与首板。** 先确认 4 层叠层、控阻、最小孔、过孔盖油和器件封装。首板依[检查表](Assembly/first-article.csv)验证 USB 正反插、刷写恢复、C6 断电唤醒、双总线并发及过冲，再测偏载、重复性、蠕变、流量和停水延迟。

## 工程复现

- [Main](Main/Main.kicad_pro) 和 [Rear](Rear/Rear.kicad_pro) 是独立的 KiCad 项目。每个目录内含本地封装、符号库和示意 STEP。保留同级 A5 作为 R2 对照。使用 R3 专用配置。
- 在工程副本内，从此目录运行 `bash src/rebuild.sh`。KC 指向 KiCad 9 的 kicad-cli，KPYTHON 需提供 pcbnew，PLOT_PYTHON 需提供 gerbonara 和 Shapely。普通 Python 需 ezdxf、Shapely 和 NumPy。此命令重建两套工程、图纸与检查，不生成投产包。
- 运行 `python src/step.py` 和 `python src/envelopes.py` 复算装配。分别使用 CadQuery 和 trimesh、python-fcl、SciPy。模型更新后 `bash src/render.sh` 可重画两面。电气和固件按各自说明重跑。预留的 12 项传感器测量仍为空。

## Recap

保留四层与两组四位总线，新增 C6 控制的主电源和可插拔 NFC 读头。

电路检查、装配模型、固件编译和主机模拟已完成。实物接线、供电唤醒和豆袋读距确认之前，暂缓投板。

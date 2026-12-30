# A5 工程复核与装配

本轮 A5 电气修订保留 A4 主板及尾板的板框、安装槽、显示屏和称重接口，改用四层主板。请先看 [四页评审图](View/Float35-A5.pdf) 和 [整机接线表](../../bom/A5/Harness.csv)。当前为工程评审稿。机械数值为静态几何结果，电气检查包含铜形提取、直流压降、局部电场和电路仿真，均未经整机样机验证。

[主板原理图](View/Main.pdf) · [尾板原理图](View/Rear.pdf) · [拆底图](View/Service.png) · [物料](../../bom/A5/BOM.csv) · [USB 与刷机](../../firmware/) · [实物检查表](Assembly/first-article.csv)

## 电气修订

[前后对比与复算说明](Electrical/README.md) · [供电、耦合与时序的检查记录](Electrical/data/checks.txt) · [路径长度](Electrical/data/routes.csv)

相对 `11d7071`，主板调整了 10 个器件的位置或面别，尾板与原理图保持原样。L2 至核心供电分流前的 B 面主干加宽至 0.52 mm，第一路称重滤波器移到 F 面，TF 与 C6 两组 SDIO 重新布线。1 A 均分模型下，HP 正向最远端压降由 66.36 mV 降至 25.93 mV。所有量化结论以仿真工况为限。USB 通信、过冲、温漂、噪声和响应速度仍须在实物验证。

## 接口与方向

| 主板 B 面 | 板端座 | 配对端候选 | 从 1 脚起 |
|---|---|---|---|
| J2 | SM06B-SRSS-TB | 尾板 J2 同型号 | GND / VBUS / GND / D+ / D− / KEY_N |
| J3 | S3B-PH-K | PHR-3 | BAT / PACK_TS / GND |
| J4、J5 | MX1.25-4P | 原厂称重插头 | 实测后选配 |
| J6 | 78171-0002 | 78172-0002 | NTC / GND |
| J7 | SM02B-SRSS-TB | SHR-02V-S-B | SPK_N / SPK_P |

针号以 [1 脚位置表](Assembly/pin1.csv) 和各连接器原厂图为准。尾板 J1 是 Type-C，主板 J1 是显示屏，两块板的 J2 才是板间线。J2 两端的 1 脚均在各自 F 面投影的低 X 端，查看主板 B 面时图像会左右翻转。禁止按 A4 的四线接法或按导线颜色推断极性。

### H01 · 电脑、开关与主板

- 尾板 Type-C 采用 TYPE-C-31-M-12，A6/B6 并到 D+，A7/B7 并到 D−，D4/D5 为低电容静电防护。CC1、CC2 在尾板各用独立 5.1 kΩ 下拉。USB 2.0 全速设备模式，标称链路速率 12 Mbit/s，5 V 受电，不提供 PD、主机或高速 OTG。
- J2.4 经 R141 22 Ω 接 U1.53 GPIO25，J2.5 经 R142 22 Ω 接 U1.52 GPIO24。P4X 出厂默认的 USB Serial/JTAG 使用这对管脚。独立高速 OTG 的 U1.49/50 没有接入。确认实际芯片的 PHY、下载和调试配置。
- VBUS 经尾板 F1 送到主板 U8 BQ24074。现有设计用 USB500 档，尚未验证普通电脑端口在枚举前、挂起、连接和启动负载下的供电条件。实测插拔、倒灌、瞬态、主机关机时 D+ 上拉行为和整机耗流，必要时调整限流或使能。不能假定任意 USB 口可单独带动整机。
- SW1 为自锁电源开关。先用万用表确认仅在锁定时 2 脚与 4 脚相通，拉低 KEY_N 使 Q1 导通，再验证 RUN。开关没有接入启动绑带。SW2 将 BOOT 拉低，SW3 将 PU 拉低。R54/R55/R56 是 10 kΩ 上拉，C76 为 1 µF。详见[刷机说明](../../firmware/README.md)。
- 成品线候选为 [Yoeruyo SH 1.0 mm](https://yoeruyo.com/products/10pc-sh-1-0mm-single-double-plug-connector-with-wire-60-80-120-1000mm-cable-2-3-4-5-12-pin-jumper-line-sh1-0-shr?variant=54919221182763)，选 **120MM / 6p / Reverse Double Head**。按这家卖方的[方向图](https://cdn.shopify.com/s/files/1/1000/5744/8747/files/S83c4bc4077434468a752468cbcf2673dh.webp?v=1785730464)选两头卡扣相背的款式。接线以 J2 的针号为准。断电逐芯测 1→1 至 6→6 和相邻线绝缘，排除 1→6 的反序线，再接入设备。
- 长度按 120 mm 含两端插头估算。[外形图](https://cdn.shopify.com/s/files/1/1000/5744/8747/files/S94d578e7838c4b3d89326f4b103a8852r_b76a9f0d-cb1b-49d9-9ef5-169580519e14.webp?v=1785730464)标注每端长 5 ± 0.25 mm，模型中两出线口之间为 110 mm。尾板座中心 u 保持 13.6 mm。线束从尾板斜向主板，平铺一层过加强筋。基准路径 107.32 mm，多出的约 2.68 mm 分散在机内空腔的高度方向，无需侧向绕回。单芯外径按 0.83 mm 计算，最小弯曲半径 3.07 mm，距壳体最近 0.385 mm。见[四组线长检查](Checks/H01-lengths.csv)。
- 六芯插头拉耳按宽 9 mm、高 2.8 mm、沿插入方向厚 1 mm 估算。主板拉耳与 J6 探头插头的静态间隙为 0.247 mm。[放大外形检查](Checks/H01-ears.csv)将三者增至 9.25、3.05、1.10 mm 后，间隙降至 0.11 mm。拉耳厚度是估值，试装时检查能否独立插拔和合盖，不能挤压 J6。
- 供应商未明确线长起止点与公差。109.5、110、110.5 mm 三组只考察总长固定时插头尺寸的影响。装配前实测两出线口间的线长、单芯外径、弯曲半径和拉耳尺寸。若标注的 120 mm 仅指线身，需另配约 110 mm 自由线长的成品线。核对线规、允许电流、压降和发热，再验证 Type-C 正反插通信、下载和恢复。

### H02 · 电池

J3 侧插，电池包有保护板和独立 TS 引线。J3.1 经 F2 接 CELL，J3.2 单独接 U8.TS。沿用 A4 电池保护板三根引线的出口，按 P+/TS/P− 走向布线，三根线在短距离内错层。模型只给自由路径，不能按 8.78 至 12.33 mm 直接裁线。电池未定型，必须由电池包供应商确认插头、极性、保护板、TS 规格、引线截面积、插拔余长、峰值电流与充电安全。PH 额定电流取决于端子和线规，F2 的 3 A 额定值不能当作插头允许的连续电流。模型以焊脚露出主板 F 面 1.30 mm 计算，距壳体约 0.505 mm，需核对焊锡高度。

### H03 / H04 · 两路称重

原插头和两根原配线保留，不剪线。断开电源并分离插头，使用 [无电测量表](Assembly/unpowered.csv) 逐一记录两路各六对阻值，确认厂家针序、激励电压和信号极性。R121–126、R131–136 默认不贴。按 [选配表](Assembly/Options.csv) 为每路选一组，禁止把两套候选同时装上。R31、R32 仍然开路，先在显示屏隔离时核对面板供电、开关及偏压波形。

### H05 · 梁温补偿

探头留在称重梁，J6 只在主板，和电池 PACK_TS 完全分开。J6.1 接 U12 ADS1115 AIN0，R80 10 kΩ 连接到 T_EX，C93 10 nF 对地，AIN1 测激励端作比值参考。按 10 kΩ 探头设计，SPMM 的完整订货号、B 值与温度标定参数待确认。

[Molex 78172-0002](https://www.molex.com/en-us/products/part-detail/0781720002) 配套尾线候选使用 30 AWG 预压端子。探头端按 40 AWG、外径 0.22 mm 假设，不能直接压进 28–30 AWG 端子。两根线在壳体固定区分别转接，各自绝缘并做应力释放。模型中两段套管外径 1.30 mm、长约 6 mm，中心在整机 Y = −71 和 −80 mm，尾线按外径 0.62 mm 建模。距离称重梁的非接触最小间隙约 0.15 mm。不得把活动段粘死在称重梁与壳体之间。复测空载零点、满行程、温漂、开短路和线束牵拉。

### H06 · 扬声器

J7 沿局部 v 方向从 14.95 mm 下移至 17.65 mm，朝 −X 侧进线，避开 C6 模组。输出为 MAX98357A 的差分 BTL，两线都不能接地。扬声器沿用原设计功能，未增加麦克风输入。请核对实际额定阻抗、扬声器腔体及尾线。

## 布线与检查范围

- 两板四层，标称总厚 1.60 mm。F / In1 / In2 / B 铜厚按 35 / 18 / 18 / 35 µm。介质厚度按 0.080 / 1.334 / 0.080 mm，FR4 相对介电常数 4.15。该叠层用于版图和复核，尚未按板厂料号确认。
- 主板外层承担器件与主要信号。In1 以地为主，在核心密集处有局部走线，非完整地平面。In2 有 V33、SYS、HP、AV3、电源与信号走线及 USB、DSI 局部参考地。两路 USB 平面铜线长约 49.7499 mm，各 2 个过孔。DSI 数据对各 13.2560 mm，时钟对各 13.2104 mm，各 1 个过孔。值来自实际布线表，不含过孔、器件、尾板和线材。等长不保证阻抗或信号质量。
- [参考地抽查](Checks/return-void.csv) 对主板 USB、DSI 线段按不大于 0.025 mm 间隔取样。以自身过孔中心 0.45 mm 为分界，分界外约 0.144 mm 的 DBG_DP 在 U1.53 出口缺少相邻地铜。需复核回流、电源完整性、USB 90 Ω 和 DSI 100 Ω 差分阻抗、抗干扰与射频。
- 最小线宽、线距均为 0.10 mm，过孔钻径为 0.18 和 0.20 mm，盘径分别为 0.38 和 0.45 mm。充电器附近 R2 向右移 0.10 mm，与 C2 的外形间隙为 0.335 mm。两板板框及接头针序不变。
- 两板的过孔中心落入贴片焊盘的数量均为 0。[主板](Checks/Main-mask.csv) 和 [尾板](Checks/Rear-mask.csv) 按贴片焊盘矩形包络筛查。[Gerber 与 Excellon 复核](Checks/plots.csv) 另从正反面铜层、阻焊层、锡膏层和钻孔文件回读主板 614 个、尾板 19 个过孔。孔边到阻焊或钢网开口的最小图面间距均为 0.10 mm。部分过孔铜环与开窗边界相切，没有正面积重叠。结果不含钻偏和阻焊套准误差。
- [物理核对](Checks/physical.csv) 读取填铜后的板文件，与导出的原理图网表、坐标、线段和过孔逐一比较。100 个端点的对应关系在 [ports.csv](Checks/ports.csv)。自建符号中有无源脚，ERC 不能验证引脚功能或替代原厂封装核对。检查电源启动顺序、料号、贴装方向及 C6 天线净空。
- [间隙表](Checks/fit.csv) 覆盖改动器件、插头和露出焊脚共 39 个包络，排除本体、自身基板及配对件。J3 到 C84 仅 0.16 mm，J6 到 R80 仅 0.19 mm，SW2 到壳体约 0.25 mm。[线束检查](Checks/wires.csv) 对 13 条新路径逐条检查，表内记录排除的预期接触端和已检查线中最近的一根。模型不含插拔运动、材料弹性、装配公差和热变形。STEP 中的器件为自建外形，需用厂家最大尺寸核对。

## 散热与塞孔工艺

[散热区放大图](View/Thermal.svg) · [五颗芯片的焊盘与锡膏面积](Checks/thermal.csv)

上版主板有 54 个过孔中心落在焊盘内。33 个原孔位已移动或取消，21 个原位散热孔改由阻焊覆盖。U1、U8、U9、U6 和 U15 的封装下现有 24 个地孔，均位于 0.50 mm 宽的阻焊带中，避开可焊表面。分开的焊盘沿用同一地脚编号，下方 B.Cu 铺地连续。钢网开口从每块焊盘边缘内缩 0.05 mm，覆盖原散热区面积的 51.3% 至 61.3%。更换封装或铺铜后要重新检查。

按[嘉立创公开工艺能力](https://www.jlc.com/portal/vtechnology.html)采用 1∶1 阻焊开窗，目标工艺为双面盖油、过孔塞油。试制前须确认板厂生产稿能保持阻焊带及铜环覆盖，并核对孔径、油墨平整度、对位能力和费用。由贴片厂复核散热焊盘与钢网。首件用 X 光检查焊料空洞和连锡，测充电及高负载温升。该设计尚未取得板厂工艺确认。

## 工程文件与复算

KiCad 坐标原点偏移为 (60,60) mm。工程局部坐标 u 向右、v 向下。主板对应整机 X = u − 37.4，Y = −105.3 − v，B 面 Z = 15.75。尾板对应 X = u − 48.2，Y = 12.6 − v，B 面 Z = 9.25。STEP 单位为 mm。Service.glb 已旋转为拆底观察方向，不作定位基准。

直接打开工程无需重建。若复算，请在**仓库副本**中进行。下列命令从 pcb/A5 执行，会按已审核的走线中心线重新生成板、原理图、本地库、铜层图与部分检查表，覆盖副本中的人工修改。KiCad CLI 和 pcbnew 使用 9.0.9，Python 3.12。KPYTHON 需要指向可导入 pcbnew 的 Python。

```sh
python3 -m pip install ezdxf gerbonara==1.6.3 shapely==2.2.0
KC=kicad-cli KPYTHON=python3 bash src/rebuild.sh
python3 -m pip install pyserial
python3 Firmware/usb_pty.py
```

src/base 的板文件 JSON 保留 A4 基准，power.csv 包含 A5 电源走线。src/thermal.py 定义分段焊盘和钢网。src/check_plots.py 临时导出并回读各层，不生成投板包。src/board.py 定义 A5 改动和预布线。src/routed 是剩余布线和过孔坐标。Copper.csv 中层号 0、1、2、3 依次为 F、B、In2、In1，−1 为过孔。检查脚本不调用自动布线器。整机模型复算读取本仓库的 [A4 装配 GLB](../../mechanical/PCB-A4/Assembly.glb)。已附生成结果，可直接打开。

```sh
python3 -m pip install cadquery==2.6.1 trimesh numpy scipy shapely python-fcl mapbox-earcut
python3 src/step.py
python3 src/h01.py
python3 src/check_fit.py ../../mechanical/PCB-A4/Assembly.glb
python3 src/service.py
bash src/render.sh
```

板级候选物料、手工复核图和整机预览图需随设计改动另行更新。参考 [KiCad 库许可例外](src/C6-LICENSE.md)、[ESP32-P4 数据手册](https://www.espressif.com/sites/default/files/documentation/esp32-p4_datasheet_en.pdf)、[USB Serial/JTAG](https://docs.espressif.com/projects/esp-idf/en/stable/esp32p4/api-guides/usb-serial-jtag-console.html) 与 [ROM 启动模式](https://docs.espressif.com/projects/esptool/en/latest/esp32p4/advanced-topics/boot-mode-selection.html)。

## Recap

两块板均采用四层，六芯线连接后板，梁温探头独立插主板 J6。设计检查与主机测试通过。

板厂需确认阻焊、过孔塞油和阻抗方案，首板仍要验证供电、正反插、刷机与称重零点。

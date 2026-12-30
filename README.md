# Ultimate Pour-Over Scale · Float

> **A5 R3 工程验证版**　[两块四层板及验证结果](pcb/A5-R3/README.md) · [NFC 试样清单](bom/A5-R3/NFC.csv) · [装配模型](mechanical/PCB-A5-R3/Assembly.glb)。R3 采用独立常供电、C6 触控唤醒和双四位总线。原厂传感器、触控和读距仍待实测，暂停投板。

一台能同时测量注水量和出液量的手冲咖啡秤。ESP32-P4X 驱动 960 × 192 AMOLED，显示重量、计时、流速和水面倒影。ESP32-C6 通过蓝牙接收 DiFluid RS 的 TDS 读数，供 P4 计算萃取率。

| 目录 | 用途 |
|---|---|
| [main](main) | P4 称重、冲煮识别、粉重记忆、触控和双核绘图 |
| [c6](c6) | C6 蓝牙桥接，独立的 ESP-IDF 工程 |
| [common](common) | 两颗芯片共用的 UART 帧协议 |
| [mechanical](mechanical) | Float 35 结构试装模型、铝框与中框单件、线束走向和装配预览 |
| [CNC](mechanical/CNC) | 6061 双槽铝框与底板的原始 STEP、表面处理及检查要点 |
| [A5 四层工程样板](pcb/A5) | [接线与检查图](pcb/A5/View/Float35-A5.pdf) · [装配模型](mechanical/PCB-A5) · [物料](bom/A5/BOM.csv) · [线束](bom/A5/Harness.csv) · [P4X USB 与板级固件](firmware) |
| [A4 主板直连](pcb/A4) | 两路称重插头直插主板，保留 USB-C 后板。[装配模型](mechanical/PCB-A4) · [走线图与纸样](pcb/A4/View/Float35-A4.pdf) |
| [BOM](bom) | [整机用料](bom/Float35.csv) · [A4 电子物料](bom/A4/BOM.csv) · [A4 线表](bom/A4/Harness.csv) · [A2 与 A3](bom/README.md) |
| [A3 接口试装](mechanical/PCB-A3) | 主板、后接口板、称重转接板及线束模型，独立于 A2 整机 |
| [tools/sim](tools/sim) | 可在 Linux 上运行的主机测试和画面模拟器 |
| [assets/flavor](assets/flavor) | [73 组风味画作图鉴](assets/flavor/flavor_atlas_73.png)、透明母版、两种 P4X 格式和风味词映射 |
| [demos/flavor](demos/flavor) | 12 款风味图的分层动画、电脑预览和 P4 v3.x 实板 RAM 演示 |
| [demos/celadon](demos/celadon) | 青瓷绿冲煮演示，可在白色锐边和微光数字间切换，支持电脑预览与 P4 v3.x RAM 运行 |
| [benchmarks](benchmarks) | 独立的 RAM 主频测试、双核分工对照和 128 位 PIE SIMD 实验 |

**开发状态**　使用 ESP-IDF v5.5.7，参考硬件为 Waveshare ESP32-P4-NANO v3.x、P4 Link R1、GT9886 和 Visionox G1323TC101FF-002。已在 v3.2 实板上用 RAM 镜像[回放模拟冲煮](benchmarks/README.md#微雪-p4-nano-v32-实板回放)。面板 TE 计数与主机刷新计数仍有偏差。整机 ADC、C6 接线和功耗仍需实测。SIMD 实验不参与默认构建。

**A5 评审**　主板和尾板各四层。[电气修订](pcb/A5/Electrical/README.md)涵盖 P4X 供电、称重输入隔离和两组 SDIO。尾板通过 12 cm 六芯成品线接入 USB-C 数据、电源和开关，电池、梁温探头和扬声器独立插接。[A5 固件](firmware)单独构建，根目录仍用于原开发板。[钻孔与开窗检查](pcb/A5/Checks/plots.csv)覆盖两板 633 个过孔，孔边至开窗最小距离 0.10 mm。投板前需确认[芯片底部塞油与钢网](pcb/A5/View/Thermal.svg)、阻抗和[首件检查](pcb/A5/Assembly/first-article.csv)。尚未实板验证。

**A4 试装**　[KiCad 工程](pcb/A4)供无电试装。原厂针序与插头配合待实测，TF 记录、触控唤醒和双路称重驱动的适配情况见[板级说明](docs/board.md#float-35-a4)。

**上板前**　先核对芯片版本、接线、供电和分区表。R1 使用 GPIO4 控制 OLED 偏压。样板可能保留出厂引导与数据分区，直接写入默认布局可能丢失数据。以下构建命令均不会烧录设备。

## 快速验证

Linux 主机安装 GCC、pthread 和标准 C 开发库后，在仓库根目录运行。测试使用模拟输入、内存存储和临时目录，不需要 ESP-IDF、蓝牙或开发板。

```sh
sh tools/sim/run.sh
```

## 先看交互

| 场景 | 操作和结果 |
|---|---|
| 自由称量 | 左半屏短按启动或暂停，长按 0.8 秒清零计时。计时中和暂停时都由用户控制，右短按只去皮。 |
| 本杯粉重 | 秒表归零，放粉后点右侧，5.0–40.0 g 的净重作为本杯粉重并去皮。普通容器去皮不会自动写入。 |
| 常用粉重 | 两路稳定至少 300 ms、波动不超过 0.2 g 时可记忆。第一次去皮后保持显示 0.0 g，再点右侧才提交。移开、重量变化、信号失效、开始计时、换页都取消待确认状态。 |
| 保存反馈 | NVS 提交成功才显示 1.5 秒绿勾。失败显示粉色叉号，保留原常用值，仍在零位时可再点重试。常用值相同时跳过写入。RAM 验证版没有 NVS，不会点亮成功绿勾。 |
| 自动冲煮 | 起冲会回溯至首个有效上升点。出液仍小于 1.0 g 时右短按可纠正为加粉，去皮并回到自由称量。出液一旦达到 1.0 g 就锁定，避免移杯时误退。左短按结束，左长按放弃。 |
| 结束 | 确认提杯或提壶后冻结时间、注水、出液与曲线。当前杯第一次有效 TDS 到达后计算萃取率。左长按归零进入下一杯，载入常用粉重，未保存时按 15.0 g。 |
| 关机 | 右长按 2 秒进入黑屏，任意触摸唤醒。自由称量或结束页静置 600 秒自动黑屏。保留原有擦除和提前松手回退。默认保留黑屏唤醒。启用双端电源控制后，C6 断开 P4X 电源并深睡，触摸后冷启动。 |

P4 使用 NVS 的 `float_scale/dose_dg_v1`，以 uint16 存储 0.1 g。写操作交给单独任务，直接检查 `nvs_set_u16` 和 `nvs_commit` 的结果。加载错误不会格式化分区。保存不依赖 C6、TF 卡或网络。

**电源控制**　按[关机和唤醒接线](docs/board.md#关机和唤醒接线)连接电源开关、关机确认和触控中断，在两端启用 `FLOAT_C6_POWER`。P4X 等待松手、NVS 回复及 TF 卸载，关闭面板后才允许 C6 切电。此功能默认关闭，P4 RAM 版保留原来的黑屏交互。

**板级扩展**　P4 支持用 ETM 锁存双路 ADC 就绪时间，以及用 SDMMC 把每杯的双路 10 Hz 数据和 TDS 记到 TF 卡。两个功能均默认关闭。详见[待机电源分工、接线与 CSV 格式](docs/board.md)。

## 接板位置

| 文件 | 职责 |
|---|---|
| `main/inputs.h` | 板载采样任务每 100 ms 交一组配对、校准、滤波后的数据。调用 `inputs_pair(us, filter_cg, server_cg, valid)`，微秒时基来自 esp_timer，重量为 0.01 g。队列满返回 false。饱和、失联、不同步时提交 valid=false。 |
| `main/scale.c` | 独立承重时先相加再舍入，给算法的两个通道始终为总重、壶重。已经是总重的串口输入只计一次。显示用总重减去皮值，出液用壶重相对起冲平台的增量。 |
| `main/cw/` | 沿用 coffee-watch 的 duo 与 pour。无温度探针时要求事前稳定平台、连续有效上升至少 4 个读数、0.5 秒和 1.5 g。若壶端先更新，只有同时满足总重增量至少 1.5 g 且不低于壶端增量时才接受此次起冲。已知物理通道不会互换。 |
| `main/flow.c`、`main/dose*.c` | 按键、状态与存储握手。数据识别在状态机之外。 |
| `main/fx_main.c` | 每帧处理称重和触摸输入，更新冲煮状态，送屏并处理关机请求。 |
| `main/render.c` | 正式固件与 RAM 测试共用的双核绘图调度。每轮等待两核完成，熄屏时每块缓冲只清黑一次。 |
| `main/fx_neon.c` | 渲染水面、字形、滤杯、长按动画与粉重保存反馈。 |
| `c6/main/bridge.c` | 接收 coffee-watch 的 DiFluid RS 蓝牙测量。校验连接代次、接收时间、测量状态和数值，带当前杯编号转发。 |
| `common/wire.c`、`common/link.c` | P4 与 C6 之间的帧和 UART 适配。默认走实验台控制台，无需指定新的板级 GPIO。 |

**板级缺口**　P4X 的实际 ADC 型号、数据就绪引脚、校准系数和 C6 连线尚未确定。工程提供已校准双路输入和可运行的 UART 适配，ADC 驱动需根据原理图接入。接入后要核对独立承重关系、正负号、串扰、采样间隔及单位。板载输入一旦到达，就接管称重直至重启。不能把两路独立承重直接当作总重和壶重。若采用外接 Timemore Black Mirror 2，可在 C6 menuconfig 中打开 FLOAT_BM2，用它的总重和壶重做台架联调。实际采用 SDIO 或 ESP-Hosted 时需替换当前 UART 传输层，并核对与 TF 的资源分配。

提滤杯采用总重下降至少 30 g、壶端没有同步下降且新平台稳定至少 1 秒的判定。提壶要求此前已有至少 15 g 出液，壶端下降至少 30 g 且持续 1.2 秒。暂时挪壶不会立即结束。确认阶段保留干净读数，结束时回溯至提起时刻。断流超过 350 ms 或出现坏样本时，正在冲煮的自动判定暂停，保留最后可靠的曲线和重量，需要左短按结束或左长按放弃。两路曲线从回溯后的起点按 0.25 秒插值，以 0.1 g 存前 720 点，超过 3 分钟继续计时和累计，保留原曲线。

### 联调帧

两端默认使用 115200 8N1 控制台。量产接线确认后，两端在 `Float scale` 菜单启用 `FLOAT_UART1` 并分别选择独立 TX 和 RX，避免与控制台日志混用。帧为固定 18 字节，小端，`FB 5A 01`、1 字节 ASCII 类型、uint32 编号、两个 int32 值、前 16 字节的 CRC-16/CCITT-FALSE。接收端跳过非帧数据。

| 类型 | 方向 | 编号与负载 |
|---|---|---|
| F | → P4 | 递增序号、独立滤杯端 cg、壶端 cg |
| W | → P4 | 递增序号、总重 cg、壶端 cg |
| X | → P4 | 递增序号、无效样本、两个值置 0 |
| A | P4 → C6 | 结束页等待的杯号，0 取消。等待时每秒更新，4 秒无更新自动撤销。 |
| T | C6 → P4 | 当前杯号、千分之一百分点、0。例如 1450 代表 1.450%。 |

**UART 台架的时间戳**　串口帧没有采样时间，P4 按读到数据的时刻计时。在 v3.2 实板上以 10 Hz 模拟 30 g/s 注水，停水 2.5 秒后移开滤杯的一次回放未自动结束。改为停水 5 秒后提杯，同一 RAM 固件识别到注水 255 g、出液 210 g，并接收模拟 TDS 1.45%，算出萃取率 20.3%。主机复现了一种可能的原因。一次读取推迟约 33 ms，下一次的表观流速就可能超过 40 g/s，触发 3 秒稳定判定。真实传感器应使用采样时刻，联调时另行检查 DRDY 和校准。

## 构建固件

先激活 ESP-IDF v5.5.7 环境。按芯片的实际修订版选择固件，两个系列均使用 `esp32p4` 目标。[乐鑫数据手册](https://www.espressif.com/sites/default/files/documentation/esp32-p4_datasheet_en.pdf)中的 ESP32-P4NRW16X 和 ESP32-P4NRW32X 对应 v3.x。[此版本 IDF 的修订版配置](https://github.com/espressif/esp-idf/blob/v5.5.7/components/esp_hw_support/port/esp32p4/Kconfig.hw_support) 将 v0.x、v1.x 与 v3.x 分成两组，两组不能共用镜像。

| 芯片修订版 | 普通固件 | RAM 临时验证 |
|---|---|---|
| v3.x，含本项目的 P4X v3.2 | 默认，v3.0 至 v3.99 | 支持，关掉 NVS 和 TF 写入 |
| v0.x、v1.x | 加载 `sdkconfig.p4-early`，v0.0 至 v1.99 | 早期芯片的低地址 SRAM 放不下当前 RAM 版代码 |

每个配置使用独立的构建目录，防止旧的 sdkconfig 覆盖修订版选项。早期 P4 仅做交叉编译。两套普通固件都假设 16 MB Flash、200 MHz PSRAM 和相同的 R1 屏幕接线。更换开发板需要重新核对供电、GPIO、Flash 容量与分区。

```sh
idf.py -B build-ram -D SDKCONFIG="$PWD/build-ram/sdkconfig" \
  -D "SDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.ram" -D P4_LINK_FX=1 build
idf.py -B build-p4 -D SDKCONFIG="$PWD/build-p4/sdkconfig" build
idf.py -B build-p4-early -D SDKCONFIG="$PWD/build-p4-early/sdkconfig" \
  -D "SDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.p4-early" build
```

C6 构建依赖 [coffee-watch 的固定版本](https://github.com/e7h4n/coffee-watch/tree/b8a706aa107bc796a2aaa040d6094acb341bf632)。构建时从该检出读取蓝牙协议，在构建目录生成适配代码，源仓库保持不变。以下命令在单独的目录中准备依赖。

```sh
export COFFEE_WATCH_DIR="$PWD/build-deps/coffee-watch"
git clone https://github.com/e7h4n/coffee-watch.git "$COFFEE_WATCH_DIR"
git -C "$COFFEE_WATCH_DIR" checkout --detach b8a706aa107bc796a2aaa040d6094acb341bf632
(cd c6 && idf.py -B build-c6 -D SDKCONFIG="$PWD/build-c6/sdkconfig" -D IDF_TARGET=esp32c6 build)
```

## 画面模拟与数据回放

`tools/sim/fx_demo.c` 只在主机上模拟注水与按键。可以单独运行 105 秒的模拟冲煮，按阶段统计单线程绘图耗时。此结果仅适合在同一台主机上对照代码改动。

```sh
mkdir -p build-sim
cc -O2 -Imain tools/sim/fx_sim.c tools/sim/fx_demo.c main/fx_common.c main/flow.c main/fx_neon.c -lm -o build-sim/fx_sim
build-sim/fx_sim bench
```

以下命令用两条线程运行 P4 帧循环，将 28 秒的模拟称重场景导出为视频。需要 FFmpeg 和 libx264。

```sh
mkdir -p build-sim
sh tools/sim/board.sh build-sim/float-board
build-sim/float-board video | ffmpeg -f rawvideo -pixel_format rgb24 -video_size 960x192 \
  -framerate 60 -i - -an -c:v libx264 -pix_fmt yuv420p -crf 14 -movflags +faststart build-sim/float.mp4
```

可选的 CSV 回放需要 Python 3 和本地 [coffee](https://github.com/e7h4n/coffee/tree/1272057051aa206b9b1864de9769bd1d34378106) 数据目录。把 COFFEE_DIR 指向该检出。脚本读取含 t_s、weight_g 和 out_g 的双路记录，前置 4 秒稳定零载，不追加人为提壶。

```sh
python3 tools/sim/replay.py "$COFFEE_DIR/data/csv" > replay.csv
```

## 实机验收

- R1 驱动与 GT9886 驱动逐字节保留。优先核对 P4 芯片版本与屏幕接线。内存版只适用于相同硬件条件下的 RAM 加载，不能当作 Flash 镜像。RAM 版控制台单独发送 `!` 可走原有的面板断电流程。
- 绘图区 `draw_arena` 固定占内部 RAM 172,016 字节。称重状态与字形路径表在启动后分配，优先使用 PSRAM。链接余量不能代表启动后可用堆。上板需检查启动日志、最大连续块和最小剩余内部内存。
- 5 秒日志含实际帧率、面板和 TE 频率、平均耗时、最大耗时和超过 14.5 ms 的帧数。若达不到 60 帧，先分析曲线、滤杯和弹簧数字的脏列，保留水面效果。
- 需实测两侧短按、提前松手、出液 1 g 边界、挪壶、提滤杯、DiFluid 实测与断连。验证 NVS 写入、重启和掉电恢复前应备份现有数据。

## 许可证

固件沿用 [Apache-2.0](LICENSE)。引用的 coffee-watch 文件遵循 MIT。独立的 QEMU 主机插件遵循 [GPL-2.0-or-later](benchmarks/tools/rv/COPYING)。来源与适用范围见 [NOTICE](NOTICE)。

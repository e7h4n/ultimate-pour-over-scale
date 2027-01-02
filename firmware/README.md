# Float 35 · C5.3 (U116.1) 正式固件

**目标硬件：主板 C5.3 / U116.1（ESP32-P4NRW32X v3.x + W25Q128JVSIQ 16 MiB），协处理器 ESP32-C6-MINI-1-N4（4 MiB Flash，负责 DiFluid RS BLE 与息屏触摸唤醒）。** 引脚映射严格对齐 [P4-GPIO.csv](../pcb/C5.3/Firmware/P4-GPIO.csv)、[C6-Pins.csv](../pcb/C5.3/Firmware/C6-Pins.csv) 与 [f33_pins.h](../pcb/C5.3/Firmware/f33_pins.h)。

### C5.3 硬件驱动清单

- **双路称重传感器（`U13` J4 / `U14` J5）**：两颗 **CS1237-SO**（`A1_CK=1 / A1_RDY=39`，`A2_CK=18 / A2_RDY=19`，无 `A_PD`）。启动时自动写入并回读校验配置寄存器 `0x5C`（`REFO_OFF=1` 外部比例基准 `AV3`、**40 Hz**、`PGA=128`、Ch A），4 点抽取输出精确 10 Hz 双路对给状态机；休眠时 `SCLK` 拉高 ≥150 µs 进入 `<1 µA` 关断。
- **v3 Pour-Over 状态机与 4 类冲中事件（`cw/duo.c` / `flow.c` / `scale.c`）**：开机 `READY` 即完整普通秤（右去皮、轻碰屏幕重量数字锁定 `DOSE`、短按左进入 `MANUAL` 锁纯普通秤）；上秤 A 持续注水 3.0 s 自动去皮回溯起冲；冲中自动识别 **SWIRL 摇杯（含 6 s `LIFT_HOLD` 缓冲）**、**STIR 搅拌**、**VALVE 聪明杯/Switch 开阀（支持两段式浸泡）**、**TOP-DOSE 上投粉自动扣重**；`SUMMARY` 未清零前放回滤杯支持 **Hot Resume 热恢复续冲**。
- **电池管理与温度（`c53_power_sense.c`）**：P4 原生 ADC1 曲线校准采样 `VSENSE`（`GPIO16`，R10/R11 1:2 分压）换算 `vbat_mv` / `SOC%`、低电告警与 `<3.28 V` 安全关机；读 `TC4056A`（`U8`）`PG_N (GPIO28)` / `CHG_N (GPIO29)` 充电状态；脉冲激励 `T_EX (GPIO10)` 5 ms 读 `J6` 外置 NTC（`GPIO17`，R80=10k，Beta 3950K）并带开/短路保护。
- **板载 NFC（`nfc_reader.c` / `tag.c`）**：直贴 `PN7160A1HN`（`U16`，I2C `0x28`，`N_SDA=4 / N_SCL=32 / N_IRQ=3 / VEN=5`，无 `N_PWR_EN`），受 `3.45–4.65 V` 电压门控；风味画展示期间放豆盘轻按右去皮直接滑走回到 `READY` 称豆。
- **I2S 扬声器功放（`c53_audio.c`）**：`NS4168`（`U15`，`I2S_CK=11 / WS=12 / D=13 / AMP_EN=14` → `J7`），平时关断零底噪，仅在唤醒/去皮/锁粉/NFC/起冲/事件打标/结束/TDS/低电时无爆音播放轻柔合成提示音。（注：C5.3 主板与后板无麦克风器件。）
- **C6 协处理器与显示/触摸**：`RM69330` 960×192 AMOLED（移除旧 `ARM` GPIO6）+ `GT9886`（经 `U18` TCA9517A 隔离）+ 4-bit SDIO 邮箱连接 `ESP32-C6-MINI-1-N4`（`C6-C53` 配置，4 MiB Flash）。

### C5.3 构建命令（ESP-IDF 5.5.7）

```bash
set -eu
root="$PWD"
out=$(mktemp -d)
build_c53() {
  local source_dir="$1" target="$2" profile="$3"
  local build_dir="$out/$profile"
  mkdir -p "$build_dir"
  cmake -G Ninja -S "$source_dir" -B "$build_dir" \
    -DIDF_TARGET="$target" -DPYTHON="$(command -v python)" \
    -DSDKCONFIG="$build_dir/sdkconfig" \
    -DSDKCONFIG_DEFAULTS="$source_dir/sdkconfig.defaults;$root/profiles/$profile.defaults"
  cmake --build "$build_dir"
}
build_c53 "$root/scale/c6" esp32c6 C6-C53      # C6 4MB BLE + 电源管理
build_c53 "$root/scale"    esp32p4 P4-C53-raw  # 首板 CS1237 原始码 + USB DIAG/BEEP
build_c53 "$root/scale"    esp32p4 P4-C53      # 标定后正式量产固件（需先生成 main/a5_unit.h）
```

首板上电后可通过 USB-C 串口发送 `PING`、`ID`、`DIAG`（回读 `VBAT/SOC/CHG/NTC/CS1237配置/NFC豆种`）、`BEEP`（测试 NS4168 扬声器）做整机自检。

---

## 历史参考（A5 R4E / R4D 说明）

两颗 ADS1232 是重量来源。起冲和提壶依赖校准后的同步重量，缺测时中断该杯并阻止提交失效结果。C6 连接 DiFluid RS 折射仪，P4 和 C6 以四位 SDIO 交换 ARM 与 TDS。板间 UART1 保留，高阻待机。C6 通过独立 UART0 烧写。

A5 R4E 调整了背面器件和探针位置，沿用下列配置文件的原名。下载前核对 [R4E 探针坐标](../pcb/A5-R4E/Firmware/Probe.csv)。旧治具的四个测点需要移位。

## 配置与构建

使用 ESP-IDF 5.5.7。C6 依赖 [coffee-watch b8a706a](https://github.com/e7h4n/coffee-watch/tree/b8a706aa107bc796a2aaa040d6094acb341bf632)，将 COFFEE_WATCH_DIR 指向该检出目录。构建时[蓝牙适配脚本](scale/c6/main/rs_transport.py)校验上游版本，在构建目录内生成仅支持折射仪的客户端。以下从本目录执行，分别用新目录生成配置。命令只构建。检查日志中的目标芯片、Flash 容量和引脚后再做首板调试。

```bash
set -eu
root="$PWD"
out=$(mktemp -d)
build_float_r4d() {
  local source_dir="$1" target="$2" profile="$3"
  local build_dir="$out/$profile"
  mkdir -p "$build_dir"
  cmake -G Ninja -S "$source_dir" -B "$build_dir" \
    -DIDF_TARGET="$target" -DPYTHON="$(command -v python)" \
    -DSDKCONFIG="$build_dir/sdkconfig" \
    -DSDKCONFIG_DEFAULTS="$source_dir/sdkconfig.defaults;$root/profiles/$profile.defaults"
  ninja -C "$build_dir"
}
build_float_r4d "$root/scale/c6" esp32c6 C6-R3
build_float_r4d "$root/scale" esp32p4 P4-R4D-raw
```

1. C6 上电先设置触摸 EXT1，再拉起 U9。首次烧写 C6 用独立 UART0。P4 仍可由后板 Type-C、BOOT 和 RESET 进下载模式。USB 正反插、工程模式、枚举和 PING/ID 都需实板验证。
2. P4-R4D-raw 只启动 USB 诊断和 ADS1232 采集，输出 A5RAW 原始码及 A5FAULT 故障提示。通电之前要根据原厂资料确定激励、量程、桥接和极性，核对 [J4/J5 无电表](../pcb/A5-R4E/Assembly/unpowered.csv)。首装选配焊盘全部开路。用台架实测数据运行 [calibration.py](validation/calibration.py) 生成该台设备的 scale/main/a5_unit.h。
3. 生成实测系数后在同一 shell 中执行 `build_float_r4d "$root/scale" esp32p4 P4-R4D`。应用使用 partitions-r4d.csv 中的 8 MiB factory 分区和 73 个原始压缩素材。每台秤单独校准，生产配置缺标定头文件时会停止编译。合成测试头文件只用于编译测试，不得用于实机。

## 首件与校准

在本目录操作。首件记录保存到仓库外，校准头文件仅供对应实物使用。

1. 将[无电测量表](../pcb/A5-R4E/Assembly/unpowered.csv)复制一份。两组插头各测六组电阻，执行 `python validation/bench.py wiring 实测.csv`。电阻只能辅助判断桥路，必须另行确认厂家额定值、线序和极性。
2. 独立 USB 探针只初始化 USB。使用 `idf.py -C probe build` 编译。完成硬件核对和烧录后，在安装 pyserial 的主机执行 `python check_usb.py "$PORT"` 验证 PING 和 ID。可用 `python ../pcb/A5-R4E/Firmware/usb_pty.py` 在 POSIX 主机上检查协议解析。
3. P4-R4D-raw 使用 USB Serial/JTAG 输出 `A5RAW,us,ch,code,valid`，通道 0、1 对应 J4、J5。每个稳定载荷分别录制至少 12 秒纯文本。运行 `python validation/bench.py capture 记录.txt` 检查原码、噪声、漂移和间隔。
4. 校准 CSV 表头为 `filter_g,server_g,j4_mean,j5_mean,holdout`。末列 0 表示拟合，1 表示独立复测。两组都测零点和两个单独加载，复测另加同时加载。用 `python validation/calibration.py 实机.csv scale/main/a5_unit.h` 生成标定头文件。工具不会覆盖已有文件。再构建 P4-R4D。
5. 按[首件检查表](../pcb/A5-R4E/Assembly/first-article.csv)分别复测电池、USB 通信、充电和高亮显示下的零点、噪声、偏载与砝码误差。以同步力阶跃和高速相机确认实际显示延迟。

## 日志与 USB 导出

[分区表](scale/partitions-r4d.csv)按 16 MiB Flash 分配，单应用 8 MiB，无第二个 OTA 槽。粉重存在 NVS。完整应用使用未加密的 brews 分区，起始 0x810000、长度 0x780000。采集版只做诊断。升级旧机器前应先备份，不能假定该区域是空白。

冲煮时以 10 Hz 缓存在 PSRAM，结束后写入 Flash，读回核对后才提交。每条 12 字节，每杯另预留 128 字节。储存按连续 32 KiB 块分配，每杯上限 8 块，样本相对起冲时间上限约 35 分 47 秒。迟到的首条有效 TDS 另行提交。硬断电可丢当前杯或最后一条 TDS。未完成的非空块不再使用。

空白分区按每杯 2,410 条可存 240 杯，长杯或残块会减少容量。写满拒写，称重继续。**无自动轮转、无擦除命令，USB 导出也不释放空间。** 日志用非零十六进制杯号区分，重号拒写。空闲时用后板 USB 连接，关闭其他串口客户端。在装有 pyserial 的主机执行下列命令。PORT 设为这台秤的串口，第二行替换成第一行列出的八位杯号。

```bash
python export_brews.py "$PORT"
python export_brews.py "$PORT" 0000002B --out .
```

工具发出 LIST 或 GET，核验完整结束行、行数和 CRC 后才新建 CSV，遇到同名文件拒绝覆盖。首件检查保存时掉电、USB 忙碌、导出后休眠和满盘提示。无线导出尚未实现。

## 运行约定

- SDMMC 槽 1 经 GPIO 矩阵连接 C6。P4 的 CMD、CLK 和 D0–D3 依次为 GPIO50、49、45、46、47、48，C6 对应 GPIO18、19、20、21、22、23。主控用 SDMMC_FREQ_DEFAULT，读回 CCCR 位宽。两组 16 字节邮箱位于功能 1 的 0x9C 和 0xAC。
- CLK 串联 R64 22 Ω。初始化后降低命令及数据脚驱动强度，驱动档位不能直接折算成 Ω。首件须测初始化和双向通信期间的振铃、采样余量和错误率。
- 两颗 ADS1232 设为 80 SPS 和 128 倍增益。采样和显示继续用原有自适应滤波，记录使用同一对数据的 10 Hz 结果。秤台和分享壶角色由标定决定。起冲只看重量。粉重未知时保留 TDS，隐藏萃取率、比例、滞留与图表落点。
- 空秤时点击屏幕中间 120 像素区域，松手后有 400 ms 让秤面回零，随后轮询单个标签。3 秒等待激活，成功后展示 5 秒。加重或离开空闲态取消扫描。标签只选本地素材，不改变称重或自动填写粉重。
- 休眠先等手指释放、NVS 回应、Flash 写入和导出完成、读头停机，再允许触控 doze。P4 停 ADC 和 SDIO，停屏，最后置 OFF_OK。C6 看到从低转高并连续 40 ms 后，释放 SDIO，关掉 U9，保持 EN 低，随后进入深睡。实际 GT9886 模组的外接供电、触摸极性、唤醒脉宽与复位地址必须实测。
- U12 以单次转换轮询。正常应用启动时读取 J6 与 T_EX 的比值，只记录热敏电阻的阻值，随后拉低激励。每次扫描前测 SYS，读数无效、低于 3.45 V 或超过 4.65 V 时保持升压关闭。3.45 V 是首板验证门限，需检查起机跌落。未实现基于实际温漂曲线的修正，也没有水温传感器。蓝牙温度计留待后续。

## 主机复核

在本目录用 GCC、binutils、zlib 开发包和装有 NumPy、SciPy 的 Python 3 执行。用例包括原始码、标定、故障回放、USB 协议、供电状态机、NCI 消息以及读头启停。读头测试用主机 zlib 替代 ESP ROM 解压，GPIO、I²C 和时钟为模拟。

```bash
work=$(mktemp -d)
for seed in 98260301 315772069 890239077
do
  bash validation/test.sh "$work/$seed"
  python validation/scenarios.py "$work/$seed" "$seed"
done
python validation/stress.py "$work/890239077"
```

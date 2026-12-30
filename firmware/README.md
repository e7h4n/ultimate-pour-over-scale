# Float 35 · A5 R3 固件

本版针对 A5 R3。P4X 使用 16 MiB 外部 Flash，C6-MINI-1-H8 使用 8 MiB。两组四位总线分占 P4X SDMMC 的两个槽。P4X 与 C6 只用 SDIO 交换 ARM 和 TDS，板载 ADC 是唯一正式重量来源。C6 只接入 DiFluid RS 折射仪。起冲与提壶判断只使用校准后的同步重量，缺测时中断本杯并阻止提交失效结果。板间 UART1 暂留走线，运行时保持输入高阻。C6 独立 UART0 下载点继续使用。

## 配置与构建

使用 ESP-IDF 5.5.7。C6 依赖 [coffee-watch b8a706a](https://github.com/e7h4n/coffee-watch/tree/b8a706aa107bc796a2aaa040d6094acb341bf632)，将 COFFEE_WATCH_DIR 指向该检出目录。构建时[蓝牙适配脚本](scale/c6/main/rs_transport.py)校验上游版本，在构建目录内生成仅支持折射仪的客户端。以下从本目录执行，分别用新目录生成配置。命令只构建。检查日志中的目标芯片、Flash 容量和引脚后再做首板调试。

```bash
set -eu
root="$PWD"
out=$(mktemp -d)
build_float_r3() {
  local source_dir="$1" target="$2" profile="$3"
  local build_dir="$out/$profile"
  mkdir -p "$build_dir"
  cmake -G Ninja -S "$source_dir" -B "$build_dir" \
    -DIDF_TARGET="$target" -DPYTHON="$(command -v python)" \
    -DSDKCONFIG="$build_dir/sdkconfig" \
    -DSDKCONFIG_DEFAULTS="$source_dir/sdkconfig.defaults;$root/profiles/$profile.defaults"
  ninja -C "$build_dir"
}
build_float_r3 "$root/scale/c6" esp32c6 C6-R3
build_float_r3 "$root/scale" esp32p4 P4-R3-raw
```

1. C6 上电先设置触摸 EXT1，再拉起 U9。首次烧写 C6 用独立 UART0。P4X 仍可由后板 Type-C、BOOT 和 RESET 进下载模式。USB 正反插、工程模式、枚举和 PING/ID 都需实板验证。
2. P4-R3-raw 只启动 USB 诊断和 ADS1232 采集，输出 A5RAW 原始码及 A5FAULT 故障提示。通电之前要根据原厂资料确定激励、量程、桥接和极性，核对 [J4/J5 无电表](../pcb/A5-R3/Assembly/unpowered.csv)。首装选配焊盘全部开路。用台架实测数据运行 [calibration.py](validation/calibration.py) 生成该台设备的 scale/main/a5_unit.h。
3. 生成实测系数后在同一 shell 中执行 `build_float_r3 "$root/scale" esp32p4 P4-R3`。应用使用 partitions-r3.csv 中的 8 MiB factory 分区和 73 个原始压缩素材。每台秤单独校准，生产配置缺标定头文件时会停止编译。合成测试头文件只用于编译测试，不得用于实机。

## 首件与校准

在本目录操作。首件记录保存到仓库外，校准头文件仅供对应实物使用。

1. 将[无电测量表](../pcb/A5-R3/Assembly/unpowered.csv)复制一份。两组插头各测六组电阻，执行 `python validation/bench.py wiring 实测.csv`。电阻只能辅助判断桥路，必须另行确认厂家额定值、线序和极性。
2. 独立 USB 探针只初始化 USB。使用 `idf.py -C probe build` 编译。完成硬件核对和烧录后，在安装 pyserial 的主机执行 `python check_usb.py "$PORT"` 验证 PING 和 ID。可用 `python ../pcb/A5-R3/Firmware/usb_pty.py` 在 POSIX 主机上检查协议解析。
3. P4-R3-raw 使用 USB Serial/JTAG 输出 `A5RAW,us,ch,code,valid`，通道 0、1 对应 J4、J5。每个稳定载荷分别录制至少 12 秒纯文本。运行 `python validation/bench.py capture 记录.txt` 检查原码、噪声、漂移和间隔。
4. 校准 CSV 表头为 `filter_g,server_g,j4_mean,j5_mean,holdout`。末列 0 表示拟合，1 表示独立复测。两组都测零点和两个单独加载，复测另加同时加载。用 `python validation/calibration.py 实机.csv scale/main/a5_unit.h` 生成标定头文件。工具不会覆盖已有文件。再构建 P4-R3。
5. 按[首件检查表](../pcb/A5-R3/Assembly/first-article.csv)分别复测电池、USB 通信、充电和高亮显示下的零点、噪声、偏载与砝码误差。以同步力阶跃和高速相机确认实际显示延迟。

## 运行约定

- TF 占用槽 0，GPIO39–44，GPIO30 检测，GPIO53 控制卡电源。无线占用槽 1，GPIO45–50 到 C6 GPIO18–23。P4X 读回 SDIO 从机 CCCR 总线宽度。两个 16 字节邮箱位于功能 1 的 0x9C 和 0xAC。当前实现传输 ARM/TDS 消息，尚无通用 Wi-Fi 数据通道。
- SDIO 从机和主机初始化后降低命令及数据脚驱动强度。TF 在挂载成功后调整，初始化期间仍由 IDF 设置。时钟保留 22 Ω 串阻。档位不能直接换算为 Ω。示波器需同时检查初始化、双向读写和 TF 写入与 C6 通信并发时的振铃、波形和错误。
- 两颗 ADS1232 设为 80 SPS 和 128 倍增益。采样和显示继续用原有自适应滤波，记录使用同一对数据的 10 Hz 结果。秤台和分享壶角色由标定决定。起冲只看重量。粉重未知时保留 TDS，隐藏萃取率、比例、滞留与图表落点。
- 空秤时点击屏幕中间 120 像素区域，松手后有 400 ms 让秤面回零，随后轮询单个标签。3 秒等待激活，成功后展示 5 秒。加重或离开空闲态取消扫描。标签只选本地素材，不改变称重或自动填写粉重。
- 休眠先等手指释放、NVS 回应、TF 写完并卸载、读头停机，再允许触控 doze。P4X 停 ADC 和 SDIO，停屏，最后置 OFF_OK。C6 看到从低转高并连续 40 ms 后，释放 SDIO，关掉 U9，保持 EN 低，随后进入深睡。实际 GT9886 模组的外接供电、触摸极性、唤醒脉宽与复位地址必须实测。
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

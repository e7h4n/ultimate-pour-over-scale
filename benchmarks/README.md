# ESP32-P4X 主频与向量绘图实验

这里的代码只用于合成输入和 RAM 测试。应用固件继续使用真实称重输入。两者共用双核绘图调度、显示、触控和称重源码。主机测试共用 `tools/sim` 里的 FreeRTOS 模拟实现。运行 [prepare.sh](prepare.sh) 会复制当前源码并在新目录打补丁，原工程保持不变。

## 在 Linux 上比对画面

从仓库根目录开始。需要 GCC、GNU patch、pthread、zlib 开发库和 Python 3。输出目录必须是新目录。

```sh
sh benchmarks/prepare.sh build-bench
(cd build-bench/float-freq && sh tools/compare.sh)
(cd build-bench/float-pie && sh tools/compare_pie.sh ../float-freq)
(cd build-bench/float-pie && python3 tools/power_test.py)
```

两个对照脚本分别比较分块版和向量版与原版的逐帧 CRC32。两个独立工程均可运行 `sh tools/check.sh`。主机测试使用模拟时钟，验证流程和异常处理。向量版在主机上执行等价的 C 代码。固定回放总长 105 秒，60.33 Hz 下共有 6,335 张目标画面。

## 构建 RAM 测试镜像

从仓库根目录开始，先按上面的方法生成工程并激活 ESP-IDF v5.5.7。

```sh
cd build-bench
(cd float-freq && sh tools/build.sh primary ../build-original)
(cd float-freq && sh tools/build-tiles.sh ../tiles primary)
(cd float-pie && sh tools/build.sh primary ../build-pie)
(cd float-pie && python tools/verify_images.py ../build-pie)
```

| 工程 | 变体 | 差异 |
|---|---|---|
| float-freq | original | 两个核分别负责屏幕左右两边 |
| float-freq | tiles | 每 8 列交替分配上半屏的合成任务 |
| float-pie | pie | 在 tiles 的基础上向量化颜色打包和水面插值 |

[float_pie.S](pie/float_pie.S) 直接使用 XespV。float_pack 使用 VMIN.U16 限幅，随后用 VUNZIP.8 提取低字节。float_wet 把 120 字节的输入列补齐到 128 字节，用两次向下取平均得到每个分量的 floor((3a+b)/4)。分块版与向量版共用 [tiles.patch](tools/tiles.patch)。向量版在此基础上通过 [vector.patch](pie/vector.patch) 接入向量函数并调整累加缓冲顺序。波浪方程与折射坐标采样保持不变。

RAM 工程关闭 NVS，只针对已确认供电和屏幕接线的 R1 测试板。不要将 RAM 镜像写入 Flash。向量版点屏前会检查全部 65,536 种 16 位输入和 65,536 对有序字节组合。正常时串口输出 `FLOAT PIE_OK`，校验不一致则输出 `FLOAT PIE_FAIL` 并退出。

## 微雪 P4-NANO v3.2 实板回放

ESP-IDF v5.5.7，原始双核分工，PSRAM 200 MHz。下表每档一杯，固定回放 105 秒，包含最后约 4 秒黑屏。提交帧率按成功提交的缓冲数除以耗时计算，冲煮帧率按冲煮阶段的提交与错过的刷新数估算。

| CPU | 提交帧数 | 全程提交帧率 | 冲煮帧率 | 错过的刷新 | 主机刷新 / 面板 TE | 判定 |
|---|---:|---:|---:|---:|---:|---|
| 400 MHz | 4,968 | 47.31 fps | 约 46.1 fps | 1,367 | 6,335 / 6,332 | INVALID |
| 200 MHz | 2,997 | 28.54 fps | 约 24.0 fps | 3,338 | 6,335 / 6,332 | INVALID |

两档各处理 1,050 对模拟读数，未发生采样调度超期、触摸错误、CPU 或 PSRAM 频率漂移。两档的 TE 计数都比主机少 3 次，超出了脚本允许的 ±1。另一次 400 MHz 取图回放中，面板 DCS 状态为 0x9C，面板及主机均未报告 DSI 错误，TE 仍少 4 次。计数差的原因尚未确认。保留原判定，数据只供定位瓶颈。未测电池电流。

RAM 镜像保留 PSRAM 内存保护和启动自检。IDF 5.5.7 在这颗芯片上按可分配堆大小设置保护范围，静态外部 BSS 会让保护范围短于自检范围。字形、称重状态和跑分统计都在启动后分配，镜像检查会拒绝非空的外部 BSS。

## 离线结果

[comparison.csv](comparison.csv) 是提交 `1b0a380` 的离线基线，汇总了冲煮阶段的指令量。每帧取串行更新加上每轮双核中较大的工作量。brew 行涵盖 4,247 帧，over400 行仅统计理论上已超过 400 MHz 帧周期的子集。按每核每周期一条指令、每帧 16.5763 ms 计算。

| 变体 | P99 指令量 | 400 MHz 理想 P99 | 400 MHz 超周期帧 | 200 MHz 超周期帧 |
|---|---:|---:|---:|---:|
| original | 7,448,151 | 18.62 ms | 132 | 1,345 |
| tiles | 6,048,984 | 15.12 ms | 2 | 1,170 |
| pie | 5,207,593 | 13.02 ms | 0 | 1,014 |

这些数值排除了库函数、内存等待、任务切换、输入和送屏等开销。实板数据见上表。冲煮阶段以外的转场也可能超时。

### 复现指令计数

在刚才的 build-bench 目录运行。需要带插件支持的 QEMU user-mode 7.2、同版本 qemu-plugin.h 和激活的 IDF 工具链。将 QEMU_INC 指向头文件目录。QEMU 执行链接后的标量绘图代码，插件根据调用次数计入两段无分支向量汇编的指令数。模拟器用 C 函数提供等价输出。

```sh
(cd float-freq && sh tools/rv/run.sh ../build-original ../counts-original)
(cd tiles/src && sh tools/rv/run.sh ../build ../../counts-tiles)
(cd float-pie && sh tools/rv/run.sh ../build-pie ../counts-pie)
(cd float-pie && python tools/rv/lanes.py ../counts-pie)
for name in original tiles pie; do
  cp "counts-$name/counts.csv" "float-pie/checks/$name-60.csv"
done
cd float-pie/tools/profile
root=$(realpath ../../..)
for name in original tiles; do
  build="$root/build-original"
  if [ "$name" = tiles ]; then build="$root/tiles/build"; fi
  sh profile.sh "$root/counts-$name" "$name"
  python analyze.py "$name" "$build/p4_link_r1.elf" "$root/counts-$name/counts.csv"
  cp "$name-lines.csv" ../../checks/
done
python ../summarize.py
```

## 测量每杯耗电

固定亮度、供电和外设。主测试把 PSRAM 固定在 200 MHz，CPU 依次运行 400 和 200 MHz。每档 105 秒回放后停止显示驱动 8 秒，CPU 保持唤醒。对照每个阶段的 missed、draw99_us、ready99_us 和 worst_stride，排除触控、时钟或 DSI 异常。测电池侧电流时排除 USB 回供和充电。

功耗表导出 CSV 表头为 `t_s,v_V,i_mA`，放电电流取正。以仪表时间轴上的首帧和 FLOAT REST 时间作为参数。例如首帧在第 10 秒，停止显示在第 116 秒，可在生成的工程里运行 `python3 tools/power.py meter.csv --start 10 --rest 116`。各窗口有重叠，每杯能耗单独读取 replay 的 mWh。

参考 [ESP32-P4 技术参考手册](https://www.espressif.com/sites/default/files/documentation/esp32-p4_technical_reference_manual_en.pdf) 第 2.7.2、4.6 和 4.7 节。

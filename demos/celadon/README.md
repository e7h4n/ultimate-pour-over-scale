# 青瓷绿冲煮演示

![青瓷绿液体、白色水柱和锐边数字，第二段注水时的 960 × 192 模拟画面](celadon.png)

滤杯里的液体从浅青瓷绿 `#9EDDD2` 向深处的 `#54D6C8` 渐变，越往下亮度越低。水柱跟着液面起伏，水柱、液面亮边和滴流保持白色。持续注水时大约每秒激起一圈主波，水滴落回水面时不会再起一圈。

轻点左半屏选 **A 档**（默认，黑底白字、锐边），点右半屏选 **B 档**（加一层淡白光晕）。切换时冲煮计时和水面倒影连续。

## 电脑预览

以下命令在 `demos/celadon` 下运行。测试需要 Linux、GCC、GNU patch 和 Python 3。生成预览还需要 Bash 和支持 libx264 的 FFmpeg。

```sh
sh host/verify.sh
```

两档各回放两次 105 秒的模拟冲煮，检查双缓冲、可视区边界、熄屏与唤醒。另取第二段注水的 6 秒检查杯内和水柱颜色。按每 90 帧切换一次的顺序，将 360 帧与各自固定档位的画面逐帧比对。

```sh
bash host/preview.sh
```

预览脚本会先运行上述测试，再生成本页的示例图 `build-host/celadon.png` 和 8 秒对比视频 `build-host/celadon-ab.mp4`。上方为 A 档，下方为 B 档。

## 微雪 ESP32-P4-NANO RAM 演示

使用 v3.x 芯片、32 MiB PSRAM、P4 Link R1 和 GT9886。已在 v3.2 上验证过这套画面。先核对[屏幕供电和接线](../../README.md)，在 ESP-IDF v5.5.7 环境下安装好 GNU patch，再构建并检查镜像。

```sh
idf.py -B build-ram build
esptool.py --chip esp32p4 image_info --version 2 build-ram/celadon.bin
```

**仅限 RAM 加载。** 确认镜像版本范围为 v3.0–v3.99、校验和与摘要有效。将 `PORT` 设为已确认的开发板串口后，用 ROM 加载器复位并启动演示。不要将此镜像写入 Flash。

```sh
esptool.py --chip esp32p4 --port "${PORT:?请先指定开发板串口}" --no-stub load_ram build-ram/celadon.bin
```

- 开场直接进入第二段注水，随后从空秤开始循环模拟冲煮。30 分钟后自动关屏。
- UART0 使用 115200 波特率。首次触摸前可发送 `a` 或 `b` 切换样式，随时可发送 `!` 结束演示。
- 开始约 3 秒后，串口输出一次 `CELADON liquid_rgb=… pour_rgb=…`。取色点为杯内 (493, 102) 和水柱 (480, 42)，读数来自送屏前的帧缓冲。面板实际色彩还受屏幕本身影响。

## 代码位置

[演示入口](main/mono.c)负责切换样式、送屏和取色。双核绘制、屏幕、触控和冲煮状态机复用[主工程](../../main)，模拟输入来自 [tools/sim](../../tools/sim)。电脑和 P4 构建都由 [prepare.sh](prepare.sh) 将[画面补丁](main/celadon.patch)应用到构建目录内的副本。正式固件的默认画面保持不变，演示不访问称重传感器、NVS 或 TF 卡。

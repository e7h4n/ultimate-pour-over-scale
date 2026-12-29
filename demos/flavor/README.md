# 风味图演示

12 款风味图共用同一套 960 × 192 渲染代码。阿洛这张先显示豆名，再依次出现茶雾、橘子和菊花。退场时按相反顺序回到纯黑。这个独立工程复用[主固件的屏幕和触控驱动](../../main)，不参与称重固件的默认构建。

## 电脑预览

在小端 Linux 主机上安装 GCC、zlib 开发包、Python 3 和 FFmpeg。进入本目录后运行以下命令。只跑测试时可以省略 FFmpeg。

```sh
sh host/verify.sh
(
  cd build-host
  ./check video | ffmpeg -f rawvideo -s 192x960 -pix_fmt bgr24 -framerate 50 -i - \
    -vf 'transpose=cclock,scale=1920:384:flags=lanczos:out_color_matrix=bt709,format=yuv420p' \
    -threads 3 -an -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
    -vcodec libx264 -crf 12 -preset fast -movflags +faststart preview.mp4
)
```

`build-host/preview.mp4` 是阿洛和蜜月水洗两张卡的完整动画，时长 17.32 秒。将 `./check video` 换成 `./check all` 可预览全部 12 张。主机以 50 FPS 采样，板上则按实际经过的毫秒数和面板同步信号推进。

## P4 RAM 演示

使用微雪 ESP32-P4-NANO v3.x、P4 Link R1、GT9886 和带 32 MiB PSRAM 的 P4。先核对[引脚和屏幕供电](../../README.md)，再启动演示。实测设备的芯片修订版为 v3.2。

先运行上面的 `sh host/verify.sh` 准备图层包，再在 ESP-IDF v5.5.7 环境中构建。工程自动加载仓库根目录的 `sdkconfig.defaults` 和 `sdkconfig.ram`。

```sh
idf.py -B build-ram -D P4_LINK_FX=1 build
python host/run_ram.py --check
```

`--check` 在本地校验固件、段地址、入口和图层包，不打开串口。上板时将环境变量 `PORT` 设为已确认的开发板串口，再执行下面的命令。它会复位指定的开发板，使用 esptool 的 ROM 接口把程序装入 RAM。不要对这个镜像执行 Flash 烧录。

```sh
python host/run_ram.py --port "${PORT:?请先指定开发板串口}"
```

- 串口从 115200 切换至 921600。先加载阿洛，再在播放期间接收其他卡片。显示 `ART BANK mask=fff` 后，12 张已全部接收，主机可断开串口。
- 每张入场 1.64 秒，停留 5.8 秒，退场 1.14 秒，随后约 80 毫秒纯黑。停留时轻点左、右侧翻页，点中间暂停或继续。暂停时仍可翻页。
- 约 30 分钟后关闭面板。复位或断电后 RAM 中的程序和图层丢失。演示不访问 NVS 或 TF 卡。

## 修改画面

| 文件 | 用途 |
|---|---|
| [host/prepare.c](host/prepare.c) | 处理透明边缘、雾层和杂点，设置每张卡的素材、中心坐标、高度、角度与入场时间，生成 `build-host/layers.dat` |
| [main/painting.h](main/painting.h) | 校验图层边界，按列记录每 8 个像素的覆盖情况，跳过全透明区域 |
| [main/motion.h](main/motion.h) | 主机和 P4 共享的时间线、亚像素移动、透明度合成和 BGR888 输出 |
| [main/flavor.c](main/flavor.c) | P4 双核交替处理 16 列宽的区域，管理双缓冲、触控、串口接收和关屏 |
| [host/feed.py](host/feed.py) | 校验并按板端请求发送图层。已有 RAM 加载器也可以在启动后用原串口调用 `stream(port, packets)` |

[演示素材目录](assets)仅包含这 12 张卡需要的输入。`palette.pak` 从[完整的 73 组风味画作](../../assets/flavor)中选取 27 份 P4FA 纹理，每条记录含 24 字节名称、三个小端 uint32（压缩长度、原始长度、CRC32）和 zlib 压缩的 BGRA8888 数据。`titles.bgr.gz` 保存按卡号排列的 12 个 208 × 192 题签。题签和旧版阿洛对照帧均为 BGR888，按屏幕列从左到右、列内从下到上排列。

## 验证记录

[实板记录](board.csv)包含从阿洛开始的一整轮动画和再次进入阿洛的记录。12 款的入场和退场实测为 **59.22–59.94 FPS**，按每段的提交帧数除以耗时计算。TE 与扫描计数用于观察面板同步情况。串口读出的帧校验值仅覆盖可视像素。

主机测试逐张检查入场、退场、可视区域边界和全黑结束帧，并与[画面校验值](host/checks.txt)和实板记录比对。杂点测试在阿洛插画区（x ≥ 208）统计任一通道亮度 ≥ 24、按八邻域相连且面积为 1–4 像素的区域。旧版有 121 处，新版有 2 处。

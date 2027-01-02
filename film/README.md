# Float 35 · Pour-over without compromise

## 普通话版

144 秒，24 fps，共 45 条[字幕](zh-Hans/Float.zh-Hans.srt)。[剪辑时间轴](zh-Hans/Float.cues.json)记录分段和配音时间。成片和音轨另存。

## 英文版

80 秒竖版产品片，1080 × 1440，24 fps，H.264 / BT.709。离屏渲染使用 ModernGL 和 EGL。秤面动画由同一仓库中的 Celadon 和 Flavor 模拟器生成，英文豆卡、镜头、材质和字幕在此目录完成合成。

## 从仓库渲染

建议使用 Linux、Python 3.12、支持 OpenGL 3.3 的 EGL 驱动、FFmpeg（含 libx264）、C 编译器、Python 开发头文件、zlib 开发头文件、DejaVu Serif、Git、patch 和 tar。请保留 Git 历史，模拟器固定在 [9a1d3e2](https://github.com/e7h4n/ultimate-pour-over-scale/tree/9a1d3e29154f0ea88d0f5504becf1ea54105e994)。在仓库根目录运行以下命令。

```sh
cd film
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python prepare.py
python render.py --start 40 --still preview.png
python render.py --output Float-35.mp4
python cover.py
```

第一次运行 `prepare.py` 会在临时目录中编译两个演示程序，生成可复用的 `ui.rgb`、`fl.bgr` 和 `volume.dat`。离线环境可将该提交的 `main`、`tools/sim`、`demos/celadon`、`demos/flavor` 按原目录结构导出，再运行 `python prepare.py --source /path/to/export`。生成过程不会修改固件或机械设计。

- 检查 GPU 可运行 `python render.py --require-gpu --start 1193 --end 1243 --output pour.mp4`。片段范围含起始帧，不含结束帧。控制台会打印 OpenGL 设备名称。多驱动系统可用 EGL 厂商配置选择 NVIDIA。
- 默认生成无声画面。用 `python render.py --audio mix.wav` 合入自行提供的 80 秒混音。片中归零、起冲、结束三个提示音的原始音轨未随代码发布。
- `cover.py` 单独输出 `Float-35-Cover.png`。修改镜头或字幕后可直接重跑对应帧。

## 素材与时间线

`scene.npz` 保存 C5.3 外观和道具的三角网格，长度单位为毫米，Y 轴向上。每个网格包含位置和法线，配套的同名加 i 数组为索引。VR 和 VY 为分享壶内壁和液面高度查找表。滤杯和分享壶参考 [V60 陶瓷 02](https://www.hario-usa.com/products/v60-ceramic-coffee-dripper-02-classic) 与 [360 mL Range Server](https://www.hario-usa.com/products/v60-range-server) 的公开外形重建，仅用于画面演示。滤杯环内齿、壶壁和装配间隙都需要实物复核后才能用于制造。

`edit.py` 控制分镜和英文字幕。开头展示整机及冲煮界面，6 秒进入铝材与玻璃细节，26 秒开始 NFC 和风味图鉴，39 秒进入冲煮，60 秒后展示提壶停表、TDS 和金杯图。CNC 镜头是工艺示意。`studio.py` 负责反射、抗锯齿与景深，`geo` 和 `pour` 两组 GLSL 着色器分别用于常规镜头和注水特写。

Inter 随附 [SIL Open Font License](Inter-OFL.txt)。其他代码许可见仓库根目录的 [LICENSE](../LICENSE) 和 [NOTICE](../NOTICE)。

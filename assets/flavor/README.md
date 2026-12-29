# 73 组咖啡风味画作

[按名称查素材](catalog.csv) · [打开完整图鉴](flavor_atlas_73.png) · [查看 12 款豆卡的演示](../../demos/flavor)

用图鉴上的 ID 查找同一幅画的透明母版和两种设备格式。例如「阿洛」由 [茶雾](masters_rgba/tea.png)、[柑橘](masters_rgba/mandarin.png)和[菊花](masters_rgba/chrysanthemum.png)组成。没有茶雾、蜂蜜等背景时，可以铺一层[咖啡叶和热气](masters_rgba/coffee_aroma.png)。

| 目录 | 每组文件 | 用途 |
|---|---|---|
| [masters_rgba](masters_rgba) | `<id>.png` | 透明 RGBA 母版 |
| [p4x_bgra8888_zlib](p4x_bgra8888_zlib) | `<id>.p4a.zlib` | 真彩，整库 5.15 MiB |
| [p4x_rgb565a8_zlib](p4x_rgb565a8_zlib) | `<id>.p4a.zlib` | 紧凑格式，整库 2.93 MiB |

[manifest.json](manifest.json) 记录每个 ID 的中英文名称、角色、原图和设备尺寸、路径与 SHA-256。按 SCA 风味轮的 110 个节点（含 85 个末级词）或 33 个豆卡风味词查 `asset_id`，也可以直接读取 `beans` 中的 12 组示例配方。

## 设备格式

每个文件单独用 zlib 解压。前 16 字节是小端序的 [P4FA 文件头](p4fa_format.h)，之后按行排列像素。格式 1 每像素依次存 B、G、R、A 四个字节，颜色未预乘透明度。格式 2 先存整张图的 RGB565 小端像素，再存同样顺序的 8 位透明度。

1 张通用背景（`bed`）和 13 张雾气、流体（`flow`）的设备尺寸是 480 × 270。42 张主体（`hero`）和 17 张前景点缀（`accent`）保持各自比例，长边为 256 像素。

## 核对文件

在仓库根目录用 Python 3 执行，无需额外依赖。

```sh
python3 assets/flavor/verify.py
```

脚本核对 219 份文件的校验值、尺寸、P4FA 头、透明度和风味映射，再用 12 组配方需要的 27 份真彩素材在内存中重建 [Demo 图包](../../demos/flavor/assets/palette.pak)，逐字节比对。默认固件不打包整套素材。

![风味画作图鉴，按编号列出素材 ID、名称、角色与真彩压缩大小](flavor_atlas_73.png)

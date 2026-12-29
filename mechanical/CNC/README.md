# Float 35 CNC 单件

每台各 1 件，材料为 6061 铝合金，表面按 100 目喷砂、黑色哑光阳极氧化。尺寸单位 mm。两份链接均指向原始 STEP，保留装配坐标。

| 零件 | 原始 STEP | 外包络 | 核对重点 |
|---|---|---|---|
| 铝框 | [D-6-Slots.step](../Parts/D-6-Slots.step) | 116 × 156 × 16.4 | 四角与立柱两侧共 6 孔。后墙两条 4.2 × 1.5 长圆槽，端部 R0.75，中间留 1.0 |
| 底板 | [Float31-Base.step](Float31-Base.step) | 102.7 × 145.35 × 4.3 | 中央梁座厚 4.0。复核实物梁的孔距、沉头配合和底部余量 |

**首件检查**　槽内去毛刺，表面处理后检查通畅度和中桥。防尘网贴尼龙中框。确认底板中央两颗小头螺丝与原厂梁匹配。STEP 未定义的加工公差、螺纹和表面处理余量需另行确认。

铝框原件与 [Parts](../Parts) 共用同一文件。底板沿用较早版本的几何，保留原文件名便于追溯。用 Open CASCADE 对底板原件和 [装配中导出的 Plate.step](../Parts/Plate.step) 做双向差集，两侧差体积均为 0 mm³，体积均为 58,175.615 mm³。两份底板文件只代表一件。

## 原件 SHA-256

```text
e41221cfe485f358adb56cfe2144aa27e10263045ddb901c3a5469474091c7cb  ../Parts/D-6-Slots.step
14ec9e31bf61b584483f79d1aaecb2dc5432ac2201cf3c9a71a2b1a0c6ec1812  Float31-Base.step
```

[整机与试装](../README.md) · [铝框安装孔](../Checks/Mounts.csv) · [声槽尺寸](../Checks/Sound.csv) · [整机 BOM](../../bom/Float35.csv)

# Float 35 电路板

## [A5 R3 四层工程验证版](A5-R3/README.md)

R3 改动了供电域、J9 和 C6 引脚。配套 [R3 BOM](../bom/A5-R3/BOM.csv) 和 [专用固件配置](../firmware/R3.md) 需成套使用。下方 A5 目录保留 R2 供复核。

## [A5 四层主板与尾板](A5/)

[接线与工艺复核图](A5/View/Float35-A5.pdf) · [散热孔与钢网](A5/View/Thermal.svg) · [拆底图](A5/View/Service.png) · [板级固件](../firmware/) · [装配模型](../mechanical/PCB-A5/)

- 主板 87 × 32.5 mm，查看 [KiCad 工程](A5/Main/Main.kicad_pro)、[原理图](A5/View/Main.pdf)和 [B 面布局](A5/View/Main-B.png)。
- 尾板 24.8 × 16.6 mm，查看 [KiCad 工程](A5/Rear/Rear.kicad_pro)、[原理图](A5/View/Rear.pdf)和 [F 面布局](A5/View/Rear-F.png)。
- [物料](../bom/A5/BOM.csv)和[线表](../bom/A5/Harness.csv)按 A5 配套。两板 J2 为 6P，接入 USB D+ 和 D−。与 A4 的 4P 线束不兼容。
- 两板均为评审稿，需按[首件记录](A5/Assembly/first-article.csv)核对工艺、供电与接口。请保留 KiCad 本地库和 Bodies 目录。

## [A4 双板直连](A4/)

主板和后板是两个独立的 KiCad 工程。克隆后保留各自的封装、符号库与 Bodies 目录。

- [主板](A4/Main/Main.kicad_pro) · [原理图](A4/View/Main.pdf) · [背面布局](A4/View/Main-bottom.png)
- [后板](A4/Rear/Rear.kicad_pro) · [原理图](A4/View/Rear.pdf) · [正面布局](A4/View/Rear-top.png)
- [物料表](../bom/A4/BOM.csv) · [接线表](../bom/A4/Harness.csv) · [装配模型](../mechanical/PCB-A4/) · [固件接口](../docs/board.md#float-35-a4)

[![两路称重线直插主板](A4/View/Direct.png)](A4/View/Float35-A4.pdf)

A4 用于无电试装。原厂针序与锁扣待实测，暂不投板。A2 整机占位与 A3 转接方案仍可在[版本表](../bom/)查阅。

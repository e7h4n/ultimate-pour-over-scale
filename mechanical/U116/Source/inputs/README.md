# 装配源数据

坐标沿用整机的 mm 坐标系，+Z 指向玻璃。这里的中间几何用于建模，交付加工件见 [CNC](../../../CNC/)。

- CNC、PrintFrame、Glass 分别是方案 B 的框体、打印框和玻璃基体。build.py 对三者使用相同的前缘缩短量。
- EarBlend、NFCWeb 为一体框使用的局部实体。分别取自 U120 R4 左耳和支柱间的 R1.5 过渡、天线引线通槽补平段。diff.py 双向切除对比生成结果与仓库的 Frame.step。
- Components.npz 仅含共用的装配网格，来源为 [a35e6c8](https://github.com/e7h4n/ultimate-pour-over-scale/tree/a35e6c855cf34aaf7bd271552ebbd27217af6a31/mechanical/PCB-C5.3) 的器件、机构与走线基准。每个零件以同名 .v 和 .f 数组保存顶点与三角形索引，索引从 0 开始。model.py 在原始走线上调整 H01、H03 和 H04，按当前 STEP、实测值与中心线生成新板、屏幕和 H08。修改封装或器件位置后要相应更新器件网格。
- [FPC-section.csv](../../../../pcb/C5.3/Assembly/FPC-section.csv) 保存排线中性轴弧长与切线方向，供 flex.py 做弯折试算。实际根部形状和最小弯曲半径仍需实测。

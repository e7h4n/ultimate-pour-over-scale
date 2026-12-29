# Float 35 · A3 接口试装

[三板 PCBA](PCBA.step) · [主板](Main-PCB.step) · [后板](Rear-PCB.step) · [Sense 转接板](Sense-PCB.step) · [线束中心线](Harness-datums.step)

本目录保存 A3 接口检查模型。各板体与线束使用整机坐标，单位 mm。PCBA 包含三块板和简化器件，回读得到 1,111 个有效实体。Harness-datums 仅含路径线。主板和后板板体分别与 [A2 主板](../Parts/Main_PCB.step) 和 [A2 后板](../Parts/Rear_PCB.step) 做双向差集，差体积均为零。该结果仅说明板体外形一致。

[原整机 STEP](../Float35.step) 保留 A2 布局与未对插的称重线。查看 A3 时，请以本目录的三板装配和 [A3 对插坐标](Transfer.md) 为准，避免重复叠放 A2 的板体、连接器和原线占位。A3 转接板上的两只插座中心距 12 mm。线尾按实物验证，先在机外对插，再连板从底面放入。

[电子 BOM](../../bom/A3/BOM.csv) · [线表](../../bom/A3/Harness.csv) · [绝缘支承](../../bom/A3/Standoffs.csv) · [针序假设](../../bom/A3/Options.csv)

尚未确定原厂针序和桥路激励上限，首装保留隔离和空跳线。以上文件用于装配验证。

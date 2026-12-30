# Float 35 · 结构与试装

[整机 GLB](PCB-A5-R3/Assembly.glb)包含壳体、称重梁、两块电路板、读头和线束。[PCBA STEP](PCB-A5-R3/PCBA.step)用于检查板级配合，另有[主板板框](PCB-A5-R3/Main-PCB.step)和[后板板框](PCB-A5-R3/Rear-PCB.step)。STEP 使用 mm，+Y 朝立柱，+Z 朝玻璃。GLB 使用 m，Y 向上。

## 加工

两件 CNC 各 1 件，6061 铝合金，100 目喷砂、黑色哑光阳极氧化。保留装配坐标。下单前确认螺纹、公差和表面处理余量。

- [铝框](CNC/Frame.step)外包络 116 × 156 × 16.4 mm。复核四角和立柱两侧的六孔。后墙两条 4.2 × 1.5 mm 长圆槽，端部 R0.75，中桥宽 1.0 mm。去毛刺后检查通畅度。[铝框图](View/aluminium.png) · [槽口图](View/slots.png)
- [底板](CNC/Base.step)外包络 102.7 × 145.35 × 4.3 mm。中央梁座厚 4.0 mm，按实物梁复核孔距和两颗小头沉头螺丝的配合。
- [尼龙中框](Parts/Frame-Nylon.step)装两条加强条。防尘网贴在尼龙内壁。其余[单件](Parts)与[整机物料](../bom/Float35.csv)配套查看。

## 试装

1. 称重梁原厂线接 J4/J5，保留原厂插头和护套。梁温探头接 J6。检查四点锁紧和偏载时的线束应力，先轻合底板检查夹线和压痕，再锁紧并复测零点。
2. 按[线表](../bom/A5-R3/Harness.csv)逐针量通断。后板 H01 用六芯线，J2 两端 1 对 1。读头 H07 用反序六芯线。电池温度端 PACK_TS 独立于梁温探头。
3. 读头中心 (−42.15, −30.55) mm，底面 Z=7.18 mm，主插头朝主板。天线预算区 13 × 27 × 2.10 mm，中心 (−44, −68.85, 16.40) mm。实际厚度、胶层、铁氧体和绝缘固定均需试装。线束不能牵拉称重件。
4. [局部间隙](../pcb/A5-R3/Checks/assembly.csv)最小约 0.1 mm。[H07 与天线引线](../pcb/A5-R3/Checks/loom.csv)名义长度 150 和 100 mm，估计最小弯曲半径分别为 2.43 和 1.28 mm。模型只检查名义包络，实物要复核线长公差、出线方向和允许弯曲半径。开盖、合盖各测读距、零点和重复性。

在工程副本的 `pcb/A5-R3` 目录运行 `python src/step.py` 重建板级 STEP，运行 `python src/check_sensors.py` 检查称重接头、梁线束和插头间隙。运行 `python src/envelopes.py` 根据整机内的固定结构和当前两板布局复核包络与间隙。后者可传入新的 GLB 输出路径。需要 CadQuery、ezdxf、NumPy、SciPy、trimesh 与 python-fcl。

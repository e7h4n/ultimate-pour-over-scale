# Float 35 · A4 两板试装

两束原厂称重线直接接主板 J4、J5。后板保留充电口和开关。机身沿用双槽六螺丝铝框与尼龙中框，省去 A3 的 Sense 板、4 个绝缘支承和 8 根短线。

[KiCad 工程](../../pcb/A4/) · [物料](../../bom/A4/BOM.csv) · [线表](../../bom/A4/Harness.csv) · [1∶1 纸样](../../pcb/A4/View/Float35-A4.pdf)

[![底面走线及主板直连](../../pcb/A4/View/Overview.png)](Service.glb)

## 选用模型

| 文件 | 用途 |
|---|---|
| [Service.glb](Service.glb) | 底面朝上，已移去底板、脚垫与立柱。查看 KiCad 器件、插头和线束路径 |
| [Assembly.glb](Assembly.glb) | 正常装配方向，包含底板和立柱。用简化的器件外包络核对空间 |
| [PCBA.step](PCBA.step) | 两块板、器件与两个假设插头外形，回读 1,106 个有效实体 |
| [Main-PCB.step](Main-PCB.step) · [Rear-PCB.step](Rear-PCB.step) | 主板和后板裸板外形 |
| [Harness-datums.step](Harness-datums.step) | 线束中心线。直径、长度见[分段表](../../pcb/A4/Assembly/wire_length.csv) |

STEP 使用整机坐标，单位 mm。GLB 单位为 m，两个视图朝向不同。原 [Float35.step](../Float35.step) 含 A2 电子件，直接叠放会产生重影。双板和线束位置以这里的 A4 模型为准。

## 无电试装

1. 保留原插头、原线及护套，先用纸样校对 100 mm 标尺、12 mm 座间距、端子方向和真实卡扣。两只座的口部中心 X −37.65、Z 13.95，J4 与 J5 的 Y 分别为 −114.70 和 −126.70。原厂针序未定，选配位全部留空。
2. H01 沿尼龙开放槽接主板 J2。称重线和后板线分别固定，不能把胶跨接到梁或底板。先轻合底板，检查绝缘层、回弹和线尾压痕。载荷模型中 H04 到底板最小估算间隙为 0.604 mm，未扣除公差。
3. 拆开底板和脚垫，释放线尾并解锁。插头沿 −X 退出 5.3 mm，再朝底部开口移 2 mm，继续沿 −X 退到总行程 6.5 mm 后移出。直接横拉到 6.25 mm 时两个插头的模型都会碰到中框。刚体检查未覆盖工具、真实卡扣和线束变形，遇阻停止。

[直退检查](../../pcb/A4/Checks/plug-slide.csv) · [分段退出](../../pcb/A4/Checks/plug-removal.csv) · [载荷估算](../../pcb/A4/Checks/loaded.csv)

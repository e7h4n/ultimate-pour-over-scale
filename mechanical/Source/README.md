# Float 35 复算

在解压副本中运行，使用 Python 3.12。所有脚本从自身目录定位输入，离线执行。输出写回副本，会更新对应 CAD 文件和表格。安装依赖时 Linux 需要提供 OpenGL、GLU 等系统库。原始 D 铝框通过 SHA-256 验证，只读。装配生成器会装入 Parts 里除中心线外的全部 STEP，请勿混放其他版本。

## 用已有单件组装

```sh
python -m pip install -r Source/requirements.txt
python Source/frame.py
python Source/nfc.py
python Source/assembly.py --core
python Source/readback.py --core
python Source/assembly.py
python Source/readback.py
python Source/views.py
```

- frame.py 检查孔位、声槽、网及与相邻 CAD 件的交体积，更新可视化用铝框 STL。
- assembly.py 重建六颗框螺丝、四颗板螺丝和若干参考体，并将 STEP 单件放回原坐标。readback.py 重新读取生成件。
- views.py 使用 meshes.npz 的命名网格，加上独立中框、托块、D 铝框、H01 中心线和 NFC 分层。静态 GLB 采用 A2 的电子件简化模型。STEP 与 GLB 独立生成，改动输入时须同步两种表示。
- nfc.py 生成天线外包络、排线试位和胶片让位刀具体。需在编辑器中调整参数时，保持各层平面高度与排线接口相符。

## 重新检查

```sh
python Source/collision.py
python Source/drop.py
python Source/boards.py
python Source/layin.py
python Source/insertion.py
python Source/loads.py
python Source/results.py
```

collision.py 先按包围盒排除，再用 Manifold 求交。FCL 计算近邻间距。碰撞输出由 results.py 逐项分类，未知组合将报错。drop.py、boards.py 与 layin.py 做装入筛查。insertion.py 检查旧插头的侧退和底部路径，保留侧退碰撞作为回归用例。loads.py 用 elastic.npz 内的双梁柔度 C、托架刚度 K 和质量差值做参数计算。结果仅适用于原梁与托架。

## 从早期几何重建

可按需单独运行。用已有单件组装时无需执行这一步。

```sh
python Source/midframe.py
python Source/h01.py
python Source/harness.py
python Source/fixtures.py
```

midframe.py 读取 Reference 中已给称重线和 NTC 让位的旧中框，回填旧窗，生成前后槽并与现有中框作双向差集。输出在 Reference。h01.py 与 lo.py 重建托块、引线外形和中心线。harness.py 重建原厂线与 NTC。fixtures.py 从网格重建部分参考件的封闭多面体，运行时间较长。上述程序不含 PCB 设计、天线电磁仿真或原整机有限元网格生成。改线后须同步修改线表、接头与相关验证参数。

如已保存两份输入压缩包，可用下列命令复核归档文件。重建 STEP 会改变文件头时间，逐字节比较应在重建前执行。

```sh
python Source/compare.py /path/to/Float34-H01.zip /path/to/Float33-Frame.zip
```

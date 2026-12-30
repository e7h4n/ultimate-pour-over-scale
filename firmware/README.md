# A5 · P4X 通信与刷机

> **A5 R3 请使用[对应配置和验证说明](R3.md)**。R3 的 GPIO21 控制读头供电，GPIO22 高电平复位触控，GPIO33 为 OFF_OK。不要把下方 A5 旧版引脚或二进制用于 R3。

适用于 **ESP32-P4NRW32X v3.x、16 MB 外置 Flash**，ESP-IDF 5.5.7，esptool 4.14.0。两个 P4 镜像均通过构建和镜像校验。目前只在主机上测试过命令解析和虚拟串口，尚无 A5 实板测量结果。不要把其中任何一个镜像刷到 C6、A4 或其他开发板。

本目录是独立的 A5 固件。仓库根目录的构建目标仍供原开发板使用。仓库提供程序源码，[工程检查](../pcb/A5/Checks/)中的镜像摘要记录了评审包构建时的结果。编译时间和 Git 版本不同会影响二进制散列。

## 首次通电前

1. 在 [装配说明](../pcb/A5/README.md) 里完成断电与工艺检查。首次只验证 P4X 和 USB，显示屏与传感器暂不接，R31、R32 和称重跳线保留开路。供电须能承受启动峰值，先测 VBUS、SYS、RUN、V33 和 P4 的复位波形。
2. 使用确认可传数据的 USB 线。打开尾部电源开关，关闭占用同一端口的串口监视器。电源开关只控制 RUN，不能作为 BOOT。请勿把裸电芯、电源正极或 5 V TTL 接到调试针脚。
3. 出厂默认的 USB Serial/JTAG 走 GPIO24/25。检查芯片型号、PHY 选择、下载模式及安全配置是否与目标相符。本项目不修改 eFuse，不包含签名或加密生产镜像。已有安全策略的器件由其正常授权流程处理。

## 手动进入 ROM

开底盖，从主板 B 面操作。按住右侧 **SW2 / BOOT** 让 GPIO35 为低，点按左侧 **SW3 / RST**。先松开 SW3，约 0.1 秒后松开 SW2。此时 GPIO36 由 R56 拉高。电脑应重新枚举端口。先核对端口名称及芯片信息。

在已启用 ESP-IDF 的终端中执行。以下用 Linux 端口举例，macOS 可用实际的 `/dev/cu.usbmodem…`。初次探测只读。

```sh
PORT=/dev/ttyACM0
python -m esptool --chip esp32p4 --port "$PORT" --before no_reset --after no_reset --no-stub read_mac
```

板上没有另加外置串口桥或 DTR/RTS 自动复位电路。正常应用运行时可验证 esptool 原生 USB 自动进入下载的能力，失效时保留以上手动路径。若始终无 USB 设备，先测电源、CC、J2 线序、GPIO35/36 和 PU，再用 3.3 V UART0 调试。TP14 是 P4 TX，接适配器 RX。TP15 是 P4 RX，接适配器 TX。共地接 TP10，适配器供电脚留空。TP12、TP13 分别测 PU、BOOT。

## USB 最小验证程序

`probe/` 只安装原生 USB Serial/JTAG 驱动，不启动显示、射频、称重或电池控制。首板优先使用它。只有完成上述检查，明确目标为可覆盖的 A5 样机且已按需要备份后，才执行写入。命令会覆盖引导、分区表和应用，不能恢复原内容。先按下方的[重建步骤](#重建和主机测试)构建 probe，以下从 firmware 目录运行。

```sh
(cd probe/build && python -m esptool --chip esp32p4 --port "$PORT" --before no_reset --after no_reset write_flash @flash_args)
```

保持 BOOT 松开，按一下 RESET。应用重新枚举后重新核对端口，运行以下命令。脚本需要 pyserial，只发送 PING、ID 两条查询，不触发刷写。

```sh
python check_usb.py "$PORT"
```

期望收到 `PONG FLOAT35 A5` 和 `ESP32-P4 rev 3.xx USB-Serial-JTAG`，版本号来自芯片。换行终止命令。应用侧协议没有写入、擦除或切换下载模式的指令。将 Type-C 翻面，重复枚举、读芯片信息、下载、复位和应用查询。每次记录电压、端口名、结果及错误计数。

## 秤应用与 C6

- `scale/` 是适配 A5 的秤应用源码，已合入面板保护逻辑和只读 USB 诊断任务。P4 UART1 使用 TX51、RX52 对接 C6 的 RX2、TX3，USB 保留给电脑。调试日志可能与查询回复交错。
- 秤应用构建目录为 `scale/build/`。显示偏压、时序、复位和连接器验证完成后，才可选用此目录的 `@flash_args` 和镜像。它与 USB 验证程序是两套互斥镜像。两者均使用 0x2000 引导、0x8000 分区表、0x10000 应用。切勿混用三个文件。
- 这次构建未开启 ADC ETM 采样、TF 记录或 C6 断电管理。NTC 比值、开短路与称重校准的主机测试不代表整机应用已完成传感器标定。
- `scale/c6/` 是 C6 桥接源码。依赖原仓库指定的 [coffee-watch 固定版本](https://github.com/e7h4n/coffee-watch/tree/b8a706aa107bc796a2aaa040d6094acb341bf632)。按上游分发方式，仅附源码、构建摘要和镜像散列，不分发含外部配置的 C6 二进制或 transport.c。C6 走独立调试口，不经后板 USB 直接刷入。

## 重建和主机测试

在干净副本中启用 ESP-IDF 5.5.7，从本仓库的 firmware 目录运行。P4 与 C6 的默认配置已写入各自的 sdkconfig.defaults，profiles 目录保留相对上游的差异。请使用各自的新构建目录，避免旧 sdkconfig 覆盖目标引脚。第三条命令需先将 COFFEE_WATCH_DIR 指向上述检出目录。

```sh
(cd probe && IDF_TARGET=esp32p4 idf.py build)
(cd scale && IDF_TARGET=esp32p4 idf.py build)
(cd scale/c6 && IDF_TARGET=esp32c6 idf.py build)
bash ../pcb/A5/Firmware/test.sh
python ../pcb/A5/Firmware/usb_pty.py
```

最后两项使用本机 C 编译器。最后一项另需 POSIX 伪终端和 pyserial，不连接任何硬件。上游面板补丁与其基线散列保留在 pcb/A5/Firmware 中，仅用于审计，切勿重复应用。

## A5 双桥验证分支

默认配置仍走原有输入。完成断电核对、传感器规格确认和安全供电检查后，可用 `CONFIG_FLOAT_A5_BRIDGE=y` 构建双路 ADS1232 原码记录程序。它保留 USB 查询，关闭面板流程。仅在本机标定和独立复查通过后，才用 `CONFIG_FLOAT_A5_CALIBRATED=y` 运行称重界面。不能同时启用旧 ETM、TF 记录、C6 断电或 RAM 模式。

[主机验证、数据格式与首件验收](validation/README.md)列出了构建步骤、原始数据和每个模型的适用范围。当前没有原厂梁的 12 个阻值或实物标定文件。

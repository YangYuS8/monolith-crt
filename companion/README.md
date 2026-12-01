# Monolith CRT · Windows 遥测上位机

桌面仿真器按 Layout 2A 的 96 × 56 mm 正面比例布置烟色主板仓、阶梯屏罩、护盖、双键和滚轮。原生 240 × 240 显示区与板载固件共用页面和按键逻辑。默认每秒约采样八次。

## 启动

在仓库根目录打开 PowerShell。使用带 Tcl/Tk 的 Python 3.11。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r companion\requirements.txt
.\.venv\Scripts\python -m companion.app
```

使用 uv 时可用 `uv venv --python 3.11 .venv` 和 `uv pip install --python .venv/Scripts/python.exe -r companion/requirements.txt` 完成前两步。

| 启动参数 | 用途 |
| --- | --- |
| `--demo` | 使用可复现的双通道波形。 |
| `--serial auto` | 搜索 VID 0x303A 的 Espressif 端口，发送遥测并接收实体按键事件。 |
| `--serial COM7` | 指定端口，可搭配 `--demo` 调试。 |
| `--snapshot-dir "$env:TEMP\monolith-companion-check"` | 无窗口采集约 7.5 秒，导出 scope、system、ai、mute 四张 1200 × 936 PNG。搭配 `--demo` 可生成逐像素可重复的快照。 |

## 面板操作

| 实物 / 鼠标 | 键盘 | 功能 |
| --- | --- | --- |
| 翻盖拨杆 | Space | 锁定或解锁控制。锁定时显示红色 SAFE LOCK，桌面模拟灯变红，实物灯按原接线说明熄灭。 |
| 横纹键 | 1 / Shift+1 | 冻结或恢复波形 / 增益回到 50 并清除 CPU 高低值。 |
| 点阵键 | 2 / Shift+2 | 循环 0.5x、1x、2x 时基 / 循环 100%、72%、46% 显示亮度。 |
| 滚动鼠标滚轮 | ↑ / ↓ | 每格调整 2 级显示增益，范围 0–100。 |
| 点击机身右侧滚轮或按鼠标中键 | Enter | 在 SCOPE、SYSTEM、AI 三页间切换。 |

两个键帽都支持按住至少 650 ms 后松手触发长按。静音锁适用于面板控制。增益作用于示波图，Windows 音频设置独立于本机面板。

## 接入 USB-C

1. 按仓库接线表连接 ST7789、EC11、MTS-102、双键及 WS2812B。GPIO19/20 留给原生 USB。用数据线连接运行 MicroPython 的 ESP32-S3。
2. 在 Thonny 选择 ESP32 解释器，把 [main.py](../firmware/main.py) 保存到板上根目录，文件名为 `main.py`。按 RST 启动，关闭占用 COM 口的串口终端或退出 Thonny。
3. 运行 `.\.venv\Scripts\python -m companion.app --serial auto`。看到 USB 后，拨动实体开关或按滚轮，桌面应同步响应。多块板或非默认 VID 时先运行 `.\.venv\Scripts\python -m serial.tools.list_ports -v`，用 `--serial COMx` 选定。
4. 保持开发板供电，退出上位机。超过三秒后屏上链路变为 DEMO。重新启动上位机即可恢复实时采样。协议、单位和锁定规则见 [USB CDC v1](../firmware/protocol.md)。

CPU、内存和网速来自 psutil。网速为主机接口汇总的每秒 KiB。GPU 取 NVIDIA 设备中最高的核心利用率，驱动不可用时显示 `--`。AI 页按 Blender、Codex、Orca、Python、Node 进程依次标记活动，标签给出进程数。RENDERING 是基于 Blender 进程存在的提示。

运行 `.\.venv\Scripts\python -m pytest -v` 验证协议、采样、页面、串口重连及固件看门狗。

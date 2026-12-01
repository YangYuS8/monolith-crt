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

两个键帽都支持按住至少 650 ms 后松手触发长按。上表是关闭 OS 联动时的行为。锁定时，面板只接受解锁操作。

## Windows 系统动作联动

从仓库根目录运行下列命令可用默认绑定联动实体开关与 Windows 音频。仅使用桌面模拟器时可省略 `--serial auto`。

```powershell
.\.venv\Scripts\python -m companion.app --enable-actions --serial auto
```

默认关闭联动。点击窗口顶部「OS 联动」可在本次运行中切换，底部快捷键说明同步更新。`OS: MIC+VOL` 表示拨杆控制默认录音设备的静音状态，滚轮每格调整默认播放设备 2 个百分点。实体或桌面拨杆锁定时静音，两个锁都释放时解除静音。连接板子后的首次拨杆报告会同步 Windows 状态。关闭联动后，音量和静音保持在最后一次设定值。`OS: ERROR` 表示动作执行失败，终端会给出原因，可检查默认音频设备或 Windows 依赖。

需要自定义时，复制示例并编辑本地配置。也可用 `--config 路径` 指定其他文件。文件缺失时使用默认值，内容错误时启动命令会指出问题。

```powershell
Copy-Item companion/config.example.json companion/config.json
```

| 配置项 | 可选值 |
| --- | --- |
| `actions.enabled` | `true` 启动时开启联动，默认 `false`。`--enable-actions` 可临时开启。 |
| `actions.volume_step` | 1 至 10 的整数，每个滚轮刻度的音量百分点。 |
| `bindings.toggle_mute` | `mic_mute`、`master_mute`、`panel_only`。前两项按拨杆位置设置绝对静音状态。 |
| `bindings.wheel_delta` | `master_volume` 或 `panel_gain`。 |
| `bindings.key1_short/long`、`key2_short/long`、`wheel_press` | 使用下列面板动作、系统动作或热键。各字段完整名称见示例文件。 |

`bindings` 位于 `actions` 内。面板动作包括 `hold_trace`、`reset_gain`、`cycle_timebase`、`cycle_brightness` 和 `cycle_page`。系统动作包括 `media_play_pause`、`media_next`、`media_prev`、`mic_mute_toggle` 和 `master_mute_toggle`。例如，把 `key1_short` 设为 `media_play_pause` 可控制播放，把 `key2_long` 设为 `hotkey:ctrl+shift+m` 可发送组合键。

热键由零个或多个修饰键（ctrl、alt、shift、win）及一个主键组成，使用加号连接。主键支持 A–Z、0–9、F1–F12、Enter、Space、Tab、Esc、四向箭头（left、up、right、down）及 Delete，大小写均可。Windows 将按键送入当前桌面，由已注册的全局快捷键或前台应用处理。串口遥测携带可选的 `os_mask`（整数 0–127）。系统绑定对应位置 1 时，板子仅上报该操作，例如旋钮调系统音量时保留面板 GAIN。切换 OS 联动后，下个采样即更新位图。关闭联动、旧主机省略该字段或超过 3000 ms 无有效遥测时，位图归零，恢复本地操作。GPIO7 接地始终锁定面板。`--snapshot-dir` 始终使用内存模拟后端。

## 接入 USB-C

1. 按仓库接线表连接 ST7789、EC11、MTS-102、双键及 WS2812B。GPIO19/20 留给原生 USB。用数据线连接运行 MicroPython 的 ESP32-S3。
2. 在 Thonny 选择 ESP32 解释器，把 [main.py](../firmware/main.py) 保存到板上根目录，文件名为 `main.py`。按 RST 启动，关闭占用 COM 口的串口终端或退出 Thonny。
3. 运行 `.\.venv\Scripts\python -m companion.app --serial auto`。看到 USB 后，拨动实体开关或按滚轮，桌面应同步响应。多块板或非默认 VID 时先运行 `.\.venv\Scripts\python -m serial.tools.list_ports -v`，用 `--serial COMx` 选定。
4. 保持开发板供电，退出上位机。超过三秒后屏上链路变为 DEMO。重新启动上位机即可恢复实时采样。协议、单位和锁定规则见 [USB CDC v1](../firmware/protocol.md)。

CPU、内存和网速来自 psutil。网速为主机接口汇总的每秒 KiB。GPU 取 NVIDIA 设备中最高的核心利用率，驱动不可用时显示 `--`。

## 实时 Orca 探针与回退

AGENT ACTIVITY 页在检测到 Blender 进程，且其合计 CPU 利用率或整机采样到的最高 GPU 利用率达到 25% 时，显示 `RENDERING` 和进程数，例如 `BLENDER x1`。空闲 Blender 允许其他任务正常显示。其后是 Orca 本地工作区中处于 `working` 的会话数，例如 `ORCA 2 WKR`。探针在后台运行 `orca worktree ps --json`，每次查询结束后至少间隔 4 秒，单次超时 3.5 秒。一次查询失败可沿用 12 秒以内的有效结果；连续失败两次或缓存年龄超过 12 秒即清空。8 Hz 遥测循环仅读取缓存。

缓存中没有工作会话时，按 Codex、Python、Node 进程回退，均未检测到则显示 `IDLE`。传入 `--no-orca-probe` 可跳过 Orca 查询，保留进程检测。`--demo` 使用内置样本。

## 首次焊板自检

1. 在安装正式固件前，用 Thonny 将 [diag_hardware.py](../firmware/diag_hardware.py) 保存到板上，打开并运行。脚本独立驱动 ST7789、GPIO 和 WS2812B。要脱离编辑器测试串口，可在空白板上将此诊断脚本保存为 `main.py`，关闭 Thonny 后按 RST。
2. 检查四边连续的 1 px 白框以及左上 TL、右下 BR。若一边消失或图像错位，检查 ST7789 的 CASET/RASET 窗口偏移。按标签核对红、绿、蓝、青、品红、黄六色及 RGB/BGR 两组小色块。红蓝互换时检查 MADCTL（0x36）颜色顺序。
3. 观察 WS2812B 每半秒依次显示红、绿、蓝、琥珀、青、熄灭。若无响应，核查 GPIO15、5 V 供电、共地和 74AHCT1G125 的方向、使能与接线。
4. 拨动 GPIO7，按下两个键（GPIO13、14）和轮轴（GPIO6）。接地时 RAW 为 0，释放时为 1，EDGES 显示采样到的跳变次数，机械抖动可能产生附加跳变。慢转 EC11，确认 GPIO4/5 均跳变、CW + 与 CCW - 反向计数，再转回起点核对净刻度。
5. 关闭占用端口的软件，运行 `.\.venv\Scripts\python -m serial.tools.miniterm COM7 115200 --eol LF`（替换端口号）。诊断屏每 200 ms 刷新，矩阵变化或距上次报告达到 1000 ms 时输出带有 `"v":1,"type":"diag"` 的 JSON 行。发送一整行 `{"v":1,"type":"ping"}` 并按 Enter，应收到 `{"v":1,"type":"pong","pins_ok":true}`。该应答确认脚本已初始化且 CDC 双向通信正常，实际接线结果以屏幕、灯和跳变计数为准。按 Ctrl+] 退出终端。
6. 结束诊断后将正式的 [main.py](../firmware/main.py) 上传为板上 `main.py`，复位后按前述 USB 接入步骤验证。诊断与正式固件运行期间均屏蔽 CDC 中的 Ctrl+C 字节，退出时恢复。桌面运行 `python firmware/diag_hardware.py` 可单独验证自检分支和 pong 格式。

运行 `.\.venv\Scripts\python -m pytest -v` 验证协议、采样、页面、串口重连及固件看门狗。

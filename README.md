# Monolith CRT · Layout 2A

> **MIT License** · ESP32-S3 · build123d · Blender 5.3 · Three.js · MicroPython
>
> [3D 交互展厅](https://yangyus8.top/monolith-crt/) · [1080p 产品短片](renders/monolith_crt_2a_trailer.mp4) · [Windows 实时仿真器](companion/README.md) · [USB 串口协议](firmware/protocol.md) · [架构与设计决策](docs/ARCHITECTURE.md) · [Agent 协作规范](AGENTS.md)

![2A 装配主视图](renders/01_hero_2a.webp)

<table>
  <tr>
    <td><img src="renders/02_top_deck_detail.webp" alt="顶部 2A 交互区特写" /></td>
    <td><img src="renders/03_rear_usbc_and_left.webp" alt="后盖与左侧 USB-C 特写" /></td>
    <td><img src="renders/04_exploded_2a.webp" alt="三轴爆炸装配全景" /></td>
  </tr>
  <tr>
    <td align="center">顶部 2A 交互区</td>
    <td align="center">后盖与 USB-C 接口</td>
    <td align="center">爆炸装配视图</td>
  </tr>
</table>

左仓透出黑金 PCB，右仓把方屏藏在 5.5 mm 深的遮光罩后。翻起橙盖可以拨动静音开关，紧邻的横纹键和点阵键用指腹就能区分。右侧滚轮转动调节本机音量值，按下切换波形页和音量页。屏上方波由程序生成，可在接通电源后直接体验。

**第一次做，先在桌面点亮屏幕，再量实物、下单外壳。** 本仓包含标称电子件包络、装配模型和零件文件。主壳本体为 96 × 30 × 56 mm，遮光罩、按键和掀起的护盖另计。默认主板按定妆规格 34 × 26 mm 建模；下面列出的现售开发板有独立的尺寸图，装壳前需要复核接口和卡位。七个打印件的具体尺寸见 [CAD 检查记录](export/cad_verification.json)。

## 在线展厅、宣传短片与桌面仿真器

- **3D 交互爆炸展厅**：在线访问 [yangyus8.top/monolith-crt/](https://yangyus8.top/monolith-crt/)（支持 360° 轨道旋转、0%–100% 三轴拆解、13 零件点击查看 CAD 体积与预算、Bright/Dark 双棚拍模式及交互式示波器与护盖开关；源码位于 [web/](web/)，导出脚本见 [src/export_glb.py](src/export_glb.py)）。
- **1080p 产品爆炸短片**：[monolith_crt_2a_trailer.mp4](renders/monolith_crt_2a_trailer.mp4)（7 秒 1080p 30fps H.264，4.88 MB；海报 [trailer_poster.webp](renders/trailer_poster.webp)，Blender 无头复现脚本 [src/render_trailer.py](src/render_trailer.py)）。
- **Windows 实时遥测上位机与 1:1 仿真器**：无需实物硬件即可在 Windows 桌面体验 Layout 2A 完整交互（实采本机 CPU / GPU / 内存 / 网络与 AI 任务负载，支持与 ESP32-S3 双向 USB CDC 同步），使用说明见 [companion/README.md](companion/README.md)，双向协议见 [firmware/protocol.md](firmware/protocol.md)。

在展厅点按滚轮或按 Enter，依次查看示波器、系统遥测和 AI 活动。上下方向键调增益，1 冻结波形，2 切换时基，Shift 加 1 或 2 对应长按。空格或橙色护盖切换 GPIO7 安全锁，W 显示接线。示波器默认使用内置双音，可切换 X/Y 轨迹。点「启用麦克风」才会请求录音，离开示波器或进入安全锁会停止采集。

展开「WebSerial 调试台」，在桌面 Chrome 或 Edge 选择 ESP32-S3 的 USB CDC 端口。诊断固件支持 Ping 并主动回报输入矩阵，正式固件可用「连续发送 8 Hz」接收演示遥测并回报面板事件。离线时可用本地回环查看帧格式。[USB CDC v1 与字段说明](firmware/protocol.md)

## 采购单

人民币单价为单台小批量备料预算，含税、运费、表面处理和供应商起订量会影响报价。淘宝适合搜成品模块，立创商城适合按料号、封装和尺寸筛选元件。

| 买什么 | 淘宝 / 立创搜索词与验货要点 | 数量 | 单价估算（元） |
|---|---|---:|---:|
| LOLIN S3 MINI V1.0.0 | WEMOS LOLIN S3 MINI ESP32-S3FH4R2 Type-C，选带 USB 座、可焊排线的普通版 | 1 | 25–45 |
| ST7789 SPI IPS 屏模块 | 1.54寸 240×240 8针 含CS 3.3V ST7789；索要 PCB 32×44×1.6、视区 27.72 方形、孔距和屏窗偏移图 | 1 | 20–50 |
| EC11 带按压增量编码器 | EC11E 11mm 金属 D轴 6mm 短轴 带按压，选约 0.5 mm 短行程；核对轴肩、轴长和扁位 | 1 | 4–15 |
| MTS-102 小型保持式拨动开关 | MTS-102 ON-ON SPDT 三脚 M6 面板套筒，选短金属杆，含螺母垫片 | 1 | 2–6 |
| 两个轻触开关 | 6×6×5 mm 四脚直插 轻触开关，5 mm 为板面至未按下柱顶 | 2 | 0.3–1 |
| 单灯 WS2812B 小板 | WS2812B 5050 单颗 DIN/DOUT 5V，核对放板空间 | 1 | 1–5 |
| 电平转换与无源件 | SN74AHCT1G125 小转接板、330 Ω 电阻、100 nF 陶瓷电容、100 µF ≥6.3 V 电解各一 | 1 套 | 3–10 |
| 紧固件 | M2×6 90°沉头内六角螺钉×4，M2 长4短铜嵌件×4，屏固定 M2×4 小螺丝×4，Ø1.6 mm 铰链销一根 | 1 套 | 5–12 |
| 辅料 | Ø8 mm 脚垫×4、细软线、小洞洞板、绝缘胶带、低收缩双组分胶、USB-C **数据线** | 1 套 | 10–30 |

电子件与辅料小计约 **71–175 元**。七件树脂打样另预留 **80–220 元**，整机备料约 **151–395 元**，工具和运费另计。选金属打印滚轮需单独询价。屏模块的零售价、外框和针序随厂家变化。[零售价格示例](https://shop.aerpu.com/product/1-54inch-lcd-module/)

LOLIN 实板为 **34.3 × 25.4 mm**，板上天线、芯片封装和针排外观与定妆用黑金板有差异。要求供应商提供侧视尺寸，测板长宽、Type-C 插口中心和外伸量；屏的安装孔中心距默认 **26.6 × 38.4 mm**。EC11 系列还有 1.5 mm 行程和不同轴长，默认模型使用 **4.5 mm 扁位尺寸、0.7 mm 按压避空**。先确认料号和尺寸再打印，尤其是排针已经焊好的模块。[LOLIN 官方尺寸与原理图](https://www.wemos.cc/en/latest/s3/s3_mini.html) · [ALPS EC11E 机械图](https://tech.alpsalpine.com/cms.media/product_catalog_ec_01_ec11e_en_611f078659.pdf)

## 一根一根接线

拔掉 USB 再焊线。表中数字是 **GPIO 编号**，直接找 LOLIN 板上同号焊盘，例如 GPIO12 找印着“12”的孔。先用黑线把各模块 GND 接在一起。屏幕选自带背光限流、标明 3.3 V 可供电的成品小板。GPIO19/20 留给原生 USB，0/3/45/46 留给启动配置，26–37 留给存储接口；板载 RGB 的 GPIO47 也空出。[官方引脚图](https://www.wemos.cc/en/latest/_images/s3_mini_v1.0.0_4_16x9.jpg) · [乐鑫 GPIO 限制](https://docs.espressif.com/projects/esp-idf/en/v5.2.1/esp32s3/api-reference/peripherals/gpio.html)

| 模块丝印或端子 | 这根线另一头 | 用途 |
|---|---|---|
| 屏 GND / VCC | G / 3V | 地与 3.3 V 供电 |
| 屏 SCL / SCK / CLK | 12 | SPI 时钟 |
| 屏 SDA / DIN / MOSI | 11 | SPI 数据输出 |
| 屏 CS | 10 | 片选 |
| 屏 DC / A0 | 9 | 区分命令和像素 |
| 屏 RES / RST | 8 | 屏复位 |
| 屏 BL / BLK | 标有高电平常亮且带限流的模块接 3V | 先按卖家背光图确认，裸背光需配限流驱动 |
| EC11 A、B | A→4，B→5 | 正交方向检测，转向相反可互换 A/B |
| EC11 C / COM | G | 旋转触点公共端 |
| EC11 SW 两脚 | 一脚→6，另一脚→G | 按下换页 |
| MTS-102 中脚 COM / 一个外脚 | COM→7，外脚→G，另一个外脚绝缘 | 导通时锁定本机控制、熄灯；开关只接逻辑输入 |
| Key1 横纹键两端 | 一端→13，另一端→G | 短按冻结/恢复，长按重置音量至 50 |
| Key2 点阵键两端 | 一端→14，另一端→G | 短按切换时基，长按切换背光亮度 |
| ESP GPIO15 | 74AHCT1G125 的 A 输入 | 灯带数据电平转换 |
| 转换器 Y 输出 | 串 330 Ω→WS2812B DIN | 看灯板箭头的输入端 |
| VBUS / G | 转换器 VCC / GND 和灯板 5V / GND | USB 的 5 V 给灯供电 |
| 转换器低有效 OE | G | 使能输出 |

100 nF 接在转换器 VCC 与 GND 之间，100 µF 接在灯板 5V 和 GND 之间，电解电容条纹负极接地。按转换器转接板丝印接线。屏 SPI 无需回读，13 专供按键。轻触开关同一侧的两只脚常常内部相通，用万用表选一对“松开断、按下通”的脚；EC11 的公共端和按压端也用通断挡确认。GPIO 内部上拉由程序开启。

## 第一次点亮

1. 在桌面接好屏幕，让主板插上 USB 数据线。LOLIN S3 MINI 通常预装 MicroPython。打开 Thonny，在解释器中选 **MicroPython (ESP32)** 和插板后新出现的 COM 口。点停止，看到 `>>>` 就已连通。需要重刷时按实际板型下载对应固件。[WEMOS 刷机步骤](https://www.wemos.cc/en/latest/tutorials/s3/get_started_with_micropython_s3.html)
2. 用 Thonny 打开本地 [firmware/main.py](firmware/main.py)，选择“另存为 → MicroPython 设备”，文件名填 `main.py`。按板上 RST，屏幕会显示琥珀与青色两路方波。程序自带 ST7789 初始化与 RGB565 显存，标准 MicroPython 的 `machine`、`framebuf` 和 `neopixel` 即可运行。
3. 断电接入滚轮、按键与灯板。拨到运行位，旋转时 VOL 每格变 2，按滚轮切页。长按阈值 650 ms，松手生效。拨到静音位后屏幕显示 MUTE，灯熄灭且调节被锁定。USB 在此时仍供电，方便继续调试。
4. 屏只亮背光时，优先对照 CS/DC/RES，确认卖家屏是四线 SPI 并有 CS。若画面偏移，修改 `Display.show()` 的 CASET / RASET 起止值；红蓝互换时调整 MADCTL（命令 0x36）的 RGB/BGR 位。也可换用 `st7789_mpy` 的 `ST7789.init()` 与 `blit_buffer()`，保留 `draw()` 和控制逻辑，注意传入驱动的 RGB565 字节顺序。[ST7789 驱动接口](https://github.com/russhughes/st7789_mpy)
5. 对接主机时，把音量变动、换页和静音状态发送到自己的 Wi-Fi 接收端，或使用支持 USB Device 的 MicroPython 固件发送 HID Consumer Control。当前交付演示本机控制，电脑系统音量和音频输出由后续主机端实现。

## 打印下单与装配

在三维猴或嘉立创 3D 选择“上传 3D 文件”，单位选 **mm**，逐件上传下表 STL，数量各 1。导出采用统一装配坐标，平台可自动居中排版；核对尺寸、壁厚和小孔提示后付款。黑透件可要求前窗细磨后局部抛光、侧面保留轻雾度，并向客服索要 2.2 mm 厚度色板。

| 上传到平台的文件 | 材料和表面 | 备注 |
|---|---|---|
| [shell_left_smoked.stl](export/stl/shell_left_smoked.stl) | 透明黑磨砂树脂，浅烟灰透光 | 前窗避开支撑点，过深染色会遮住 PCB |
| [shell_right_main.stl](export/stl/shell_right_main.stl) | 高韧树脂，暖炭灰细哑面 | 深屏罩、滚轮窗与顶面纹理保持清晰 |
| [shell_back_plate.stl](export/stl/shell_back_plate.stl) | 深炭黑韧性树脂或 PA12 | 服务盖连着两条底托，四个脚垫槽朝下 |
| [thumbwheel.stl](export/stl/thumbwheel.stl) | 韧性树脂喷钢色；金属版选 316L 后精修 | 遮蔽 D 孔、去除齿尖毛刺 |
| [toggle_guard_orange.stl](export/stl/toggle_guard_orange.stl) | 红橙韧性树脂或哑光信号橙喷涂 | 双耳孔避漆，耳根最小壁厚 1.3 mm |
| [key_1_ridged.stl](export/stl/key_1_ridged.stl) | 哑光深枪灰韧性树脂 | 横纹朝上，裙边朝内 |
| [key_2_dotted.stl](export/stl/key_2_dotted.stl) | 同一批枪灰树脂 | 点阵朝上，单边滑配余量 0.35 mm |

1. 先干装。拨杆装入中缝附近 Ø6.3 孔，装配 12.1 × 8.15 mm 金属矩形压片后锁紧面板螺母（可用随开关供应的适配压片，也可按座槽尺寸裁片并开 M6 过孔），橙盖双耳与支耳对齐后穿销。两只键帽从壳内送入沉槽，随后装轻触板，试按能回弹再固定小板。
2. 显示模块从后方装入，排针朝后，四孔落在支撑台上。用短 M2 螺丝轻轻固定；先以实物叠厚确认螺尖余量。EC11 侧装入防转托架，测试 D 轴与滚轮，在实物开关行程内可按下并回弹。用绝缘垫片与少量可修整胶固定托架内的器件本体，避开旋转轴。
3. 主板的芯片面朝前、USB-C 向左，先让插口对准阶梯孔，再定位上下板边。在板后固定 WS2812B，灯面朝仓内。测试常用 Type-C 插头可完全插到底。线束从两仓后侧走，留出滚轮、拨杆与两键的活动范围。
4. 后盖四个柱孔为 Ø3.2 mm、外柱 Ø6 mm。热塑料打印件按所购嵌件厂家的底孔与温度表，用平头热压工具垂直压入至齐平。**光固化透明树脂和喷漆树脂采用冷装嵌件加双组分胶**，先用废件试配和固化；如嵌件要求更大底孔，改 `INSERT_D` 重新打印。胶只落在外圆，装配前让胶完全固化。
5. 对齐中缝企口，把后盖两条底托推入壳底导槽，四角 M2×6 沉头螺丝交叉拧至贴平即可。四个 Ø8 mm 脚垫贴入 1 mm 深凹槽。最后依次复测 USB、屏幕、旋转、按压、两键和静音拨杆。

## 换板后重新生成

从 [src/params.py](src/params.py) 顶部改毫米值。X 向右、Y 向后、Z 向上，前面板为 Y=0，桌面为 Z=0。量主板时改 `ESP_W/H` 和中心位置，确认 `USB_Y/Z`、插头沉台、PCB 厚度。换屏时同时改 `TFT_W/H`、`ACTIVE`、`TFT_HOLES` 及玻璃中心。换滚轮时改 `SHAFT_D`、`D_FLAT`、轴肩和 `ENC_TRAVEL`。喷漆留厚可通过 `CLEARANCE` 调整。

```powershell
.\.venv\Scripts\python.exe src\build_all.py
.\.venv\Scripts\python.exe src\verify_cad.py
```

首条命令生成 7 份打印 STEP、7 份 STL、整机 STEP、6 份电子参考 STL、材质分区索引与检查 JSON。第二条独立重建并复检。查看报告的 `passed`、每件 `solids/closed/valid` 以及两组 `intersections_mm3`。数字验收覆盖模型中的零件；线束弯折、涂层厚度、商家公差和拧紧后的受力需要实物试装。

Blender 的材质、灯光、动作和四台相机均保存在 [monolith_crt_2a.blend](renders/monolith_crt_2a.blend)。停在第 1 帧可看装配态，播放时 Hero 相机随拆解拉远，第 60 帧也可单独使用 Exploded 相机。四张展示图与完整文件索引见 [DELIVERY.md](DELIVERY.md)。

## 工程架构与开发者文档

参与开发或交接给 AI Agent 时，从 [Agent 协作规范](AGENTS.md) 查找源码和验收命令，从 [架构与设计决策](docs/ARCHITECTURE.md) 查阅跨模块契约与实板验证边界。

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。

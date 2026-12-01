# Monolith CRT · Layout 2A 工程架构

本文以 `f7ca84e` 为实现基线。文中的 **In-Flight v2** 指随实体控制升级 PR 合入的 v2 契约；USB 线上帧的版本字段仍为 `"v":1`。日常修改入口和可复制的验收命令见 [Agent 协作规范](../AGENTS.md)，焊接和装配见 [装机手册](../README.md)。

## 系统全景

```mermaid
flowchart LR
    P["src/params.py"] --> G["src/parts.py 与 src/electronics.py"]
    G --> B["src/build_all.py 与 src/verify_cad.py"]
    B --> E["export/step 与 export/stl、export/ref"]
    B --> Q["export/cad_verification.json"]
    E --> S["src/studio.py 建立展示场景"]
    S --> F["renders/monolith_crt_2a.blend"]
    F --> T["src/render_trailer.py"]
    T --> V["renders/monolith_crt_2a_trailer.mp4"]
    F --> X["src/export_glb.py"]
    Q --> X
    X --> M["monolith_crt_2a.glb 与 parts.json"]
    M --> W["web/ Three.js 展厅"]
    L["web/src/data/wiring.ts 与 web/src/wiring.ts"] --> W
    W --> A[".github/workflows/pages.yml"]
    A --> U["https://yangyus8.top/monolith-crt/"]
```

```mermaid
flowchart LR
    H["Windows 遥测：psutil 与 nvidia-smi"] --> C["companion/ 采样、串口桥与 1:1 仿真器"]
    O["In-Flight v2：异步节流 Orca 探针"] -.-> C
    C -.-> K["In-Flight v2：可选 Windows Core Audio 与热键"]
    C <--> N["USB CDC v1 NDJSON · 115200 8N1 · 每行最多 256 B"]
    N <--> D["ESP32-S3：firmware/main.py"]
    N <--> I["In-Flight v2：firmware/diag_hardware.py 独立首亮诊断"]
    D --> LCD["ST7789 显示屏"]
    ENC["EC11、MTS-102、Key1 与 Key2"] --> D
    D --> LV["74AHCT1G125"]
    LV --> LED["WS2812B"]
```

## ADR-001 · Layout 2A 分舱与零干涉验收

左侧烟熏透明仓让使用者能观察主板和舱灯。右侧 5.5 mm 阶梯屏罩为方屏遮光；顶部橙色护盖须翻起才能触及 MTS-102，横纹与点阵键帽可盲辨。右侧 80 齿滚轮与 EC11 的 D 轴配合，将旋转和按压集中在同一触点。主壳宽 × 深 × 高为 **96 × 30 × 56 mm**，前罩和掀起的护盖另计。默认壁厚 2.2 mm，滑配单边余量 0.35 mm。[定妆参考](reference_concept_2a.jpg) · [尺寸与料件 ID](../src/params.py)

`PRINTED` 的七件包括左壳、右壳、服务后盖、滚轮、护盖和两只键帽。`REFS` 的六组是主板、屏、编码器、拨杆、双轻触开关和灯板。校验对原生几何和回读 STEP 分别执行下表，回读时七个打印件取自独立 STEP，电子参考件取自整机 STEP 的命名子件。[建模入口](../src/build_all.py) · [校验实现](../src/verify_cad.py)

| 每种表示的检查 | 数量 | 通过条件 |
| --- | ---: | --- |
| 静态配对 | 78 | 21 对打印件、42 对打印件与电子件、15 对电子件，交集均为 0.0 mm³。 |
| 护盖与两壳、拨杆的干涉 | 7 | 0°、−10°、−25°、−45°、−75°、−90°、−113° 各采样位置均为 0.0 mm³。 |
| 滚轮全按端点 | 1 | 向内 0.7 mm 时与右壳及编码器交集为 0.0 mm³。 |
| 后盖通规 | 4 | Ø2.38 mm 通规沿 Y 轴贯穿各 Ø2.4 mm 螺钉孔，自始至终避开盖板实体。 |

两轮共 **180 项**交集检查。每个打印件还须有效、闭合、正体积且仅含一个实体；每个二进制 STL 按共享端点统计，每条边必须恰连两个三角面。变更后检查报告顶层 `passed` 及 `native`、`step`、`stl` 明细。运动验收覆盖表中离散位置，连续展厅分解轨迹另见 ADR-002。[原始检查记录](../export/cad_verification.json) · [交付测量](../DELIVERY.md)

## ADR-002 · 柔性线束由展厅动态生成

STEP/STL 用于刚体装配与打印，GLB 保留可独立移动的零件。若把飞线固化在任一模型中，端点会在分解时脱离插针，或把多个打印件连成一体。接线层另用 `wires` 定义 21 根实际连接（屏 8、EC11 5、拨杆 2、双键 3、灯板 3，含供电与地）。编号遵循 README；主板槽位为示意，EC11、双键及灯板用表面示意触点，焊接以实板丝印为准。[接线数据](../web/src/data/wiring.ts) · [接线表](../README.md#一根一根接线)

`wiringOverlay` 首次启用时为每根线分配 48 段。两端导向点分别跟随模块和主板，中段绕到移动屏幕后腔，控制线从屏侧绕行。0%–100% 分解期间，位移改变时就地写入线段端点并标记 `needsUpdate`。按 **W** 开启默认关闭的接线层，首次开启时 X-Ray 淡化右壳与后盖；从模型或目录选模块都能查到端子、GPIO 和线色，反向选主板或总线可查看相连模块。预热后的 12.4 秒往返采样约 **70 fps**，新增 WebGL `createBuffer` 调用为 **0**；这是原测试机的记录。[走线实现](../web/src/wiring.ts) · [外壳透视](../web/src/studio.ts) · [Pinout 检查器](../web/src/main.ts) · [测量记录](https://github.com/YangYuS8/monolith-crt/pull/4)

**已知轨迹限制。** 原 CAD 展示的直线爆炸位移使拨杆焊片在 **32%–34%** 短暂经过 TFT 玻璃，附近导线在 **31%–35%** 轻微局部重叠。该结果按 1% 步长采样，导线仍随焊片运动。复核分解动画时应查看这一区间；实际布线和装配顺序以首件为准。[轨迹检查记录](https://github.com/YangYuS8/monolith-crt/pull/4)

## ADR-003 · 统一坐标、隔离渲染与 Pages 发布

1. **CAD → Blender。** CAD 原点在左前底部，X 向右、Y 向后、Z 向上，单位 mm。`studio.py` 导入 STL 时设置 `global_scale=0.001` 并应用缩放，场景保持 Z-up，单位换为米。[参数](../src/params.py) · [场景脚本](../src/studio.py)
2. **Blender → glTF。** `export_glb.py` 从已保存场景取第 1、60 帧的世界位置。`gltf_xyz` 把米制坐标转成 Y-up 的 `(x, z, -y)`，将装配位置和位移差写入 `assembled`、`delta`；GLB 以 `export_yup=True` 导出装配态。零件 ID 连接 GLB 节点与 13 行元数据。导出器从 CAD 报告填入打印件尺寸和体积，电子件体积为 `null`。走线的原始点仍以 CAD 毫米保存，在 Web 端换轴并乘 0.001。[导出器](../src/export_glb.py) · [零件元数据](../web/src/data/parts.json)
3. **短片。** GLB 与短片各自在后台打开同一份 blend，只写派生文件。既有短片由 RTX 3060 Laptop GPU、Cycles OptiX、48 采样渲染。脚本优先 `OPTIX`，其次 `CUDA`，使用 Blender 内置 FFmpeg 写 H.264 MP4，1920 × 1080、30 fps、210 帧共 7 秒。禁止连接桌面 Blender MCP 或把脚本中的临时场景改动保存回源文件。[短片脚本](../src/render_trailer.py) · [渲染记录](https://github.com/YangYuS8/monolith-crt/pull/2)
4. **发布。** `pages.yml` 在推送至 `main` 或手动触发时用 Node 20 在 `web/` 执行 `npm ci`、`npm run build`，上传 `web/dist` 再部署至 GitHub Pages。Pages 根据账户自定义域名把旧入口以 HTTP 301 重定向至相同项目路径。Vite 的 `base: './'` 和 GLB 加载器的 `import.meta.env.BASE_URL` 使资源相对于该路径解析。棚拍环境由本地 Three.js `RoomEnvironment` 生成，展厅无需外部 CDN。[工作流](../.github/workflows/pages.yml) · [Vite 配置](../web/vite.config.ts) · [旧入口](https://yangyus8.github.io/monolith-crt/) · [线上展厅](https://yangyus8.top/monolith-crt/)

## ADR-004 · 单文件固件与 USB CDC v1

板上仅需复制 `firmware/main.py`，使用 MicroPython 自带的 `machine`、`framebuf`、`neopixel`。硬件初始化延迟至运行入口，CPython 可导入 `Console`、`Device`、帧解析与绘图逻辑做模拟测试。下表数字均为 GPIO 编号。[固件与 PINS](../firmware/main.py) · [端子接法与供电](../README.md#一根一根接线)

| GPIO | PINS 键 | 信号与接法 |
| --- | --- | --- |
| 4、5 | `a`、`b` | EC11 正交 A、B，COM 接地 |
| 6 | `sw` | EC11 按压，另一端接地 |
| 7 | `mute` | MTS-102 中脚 COM，一个外脚接地，导通锁定 |
| 8 | `rst` | ST7789 RES / RST |
| 9 | `dc` | ST7789 DC / A0 |
| 10 | `cs` | ST7789 CS |
| 11 | `mosi` | ST7789 SDA / DIN |
| 12 | `sck` | ST7789 SCL / CLK |
| 13、14 | `k1`、`k2` | 横纹键、点阵键，各自另一端接地 |
| 15 | `led` | 74AHCT1G125 的 A 输入，Y 经 330 Ω 到 WS2812B DIN；转换器和灯板接 5 V 并共地，OE 接地 |
| 19/20 | 保留 | 原生 USB |
| 0/3/45/46 | 保留 | 启动配置 |
| 26–37 | 保留 | 存储接口 |
| 47 | 保留 | 板载 RGB |

主机使用 115200 8N1，以 8 Hz 为目标发送 `telemetry`；板端回送 `event`。每行一个 UTF-8 JSON 对象，含 LF 最多 256 B，CRLF 也计入限额。`LineReader` 可拼接分段读取，超长行丢弃至下一次 LF。`Device.step` 仅在收到有效遥测后刷新看门狗；3000 ms 边界仍在线，超过即清除软件锁、保留 GPIO7 物理锁及用户设置，改用 `DEMO` 数据。下一帧有效遥测恢复 `USB`。拨杆上报绝对位置，在首帧和持续传输期间约每 1.5 秒补报；按键与滚轮事件断线后不重放。[协议与帧样例](../firmware/protocol.md) · [主机编解码](../companion/protocol.py)

**In-Flight v2 · 随实体控制升级 PR 合入的 v2 契约。** 在 `firmware/main.py` 的 MicroPython 运行路径启用 `micropython.kbd_intr(-1)`，防止串口输入打断主循环，保留 CPython 导入能力。独立单文件 `firmware/diag_hardware.py`（In-Flight v2）用于首亮：绘制 240 × 240 边框和 RGB 色序、扫描 WS2812、显示 GPIO 与 EC11 正交输入矩阵。诊断串口应对 `{"v":1,"type":"ping"}` 返回 `{"v":1,"type":"pong"}`。此回环属于诊断脚本；基线正式协议只接收遥测和事件。

## ADR-005 · Windows 遥测、共享仿真与 OS 动作

`Sampler` 从 psutil 采 CPU、RAM 及收发字节差分（KiB/s），后台用 `nvidia-smi` 取各 GPU 中最高利用率，失败时显示缺测。基线按 Blender、Codex、Orca、Python、Node 的进程名推断活动；例如检测到 Blender 即标为 `rendering`，该标签只反映进程存在。[采样实现](../companion/telemetry.py)

Windows 仿真器依 Layout 2A 面板比例布置控件，与板端共用 `Console` 和 `draw_screen` 的 240 × 240 画面。滚轮按压依次进入 **SCOPE / SYSTEM / AI**；拨杆或软件锁显示第四种画面 **MUTE**。旋转一格调整两级显示增益，基线只改变控制台状态。`Bridge` 独占串口，断线重连只发送最新遥测。基线 **47 项 pytest** 覆盖帧边界、模拟串口重连、看门狗、遥测、绘图与桌面控件。[仿真器](../companion/simulator.py) · [绘图适配](../companion/display_renderer.py) · [串口桥](../companion/serial_bridge.py) · [基线验收](https://github.com/YangYuS8/monolith-crt/pull/1)

**In-Flight v2 · 随实体控制升级 PR 合入的 v2 契约。** 下列是合流核对项，文件名为约定落点。合入后按最终实际导出文件名、符号和 CLI 参数名复核文档、配置样例与测试。

| 约定落点 | 验收行为 |
| --- | --- |
| In-Flight v2 · `companion/actions.py` | 可选 Windows Core Audio 麦克风与主音频静音按目标状态幂等设置，重复拨杆心跳不得翻转静音。支持音量步进、媒体控制及 `SendInput` 热键。pytest 与 `--snapshot-dir` 强制 Dry-Run，仅记录意图，宿主机麦克风、主音量与输入队列均不得被写入。 |
| In-Flight v2 · `companion/config.py`、`companion/config.example.json` | 配置加载与示例共同说明实体控件和 OS 动作的映射。最终 CLI 选项以合入实现为准。 |
| In-Flight v2 · `companion/orca_probe.py` | 后台异步探测，两次探测间隔至少 4 秒，子进程无弹窗且设硬超时。不可用或超时即回退至 psutil 进程识别，UI 和遥测继续刷新。 |

## 仓库目录索引

| 基线位置 | 内容与边界 |
| --- | --- |
| 根目录 | README 装机手册、AGENTS 协作指南、DELIVERY 机械与图像交付记录、MIT LICENSE、Python 建模依赖及忽略规则。 |
| [docs/](.)、[assets/](../assets/) | 架构与 Layout 2A 定妆图；`assets/oled_ui.png` 为展示场景屏纹。 |
| [src/](../src/) | `params.py`、`geometry.py`、`parts.py`、`electronics.py` 构造几何；`build_all.py`、`verify_cad.py` 交付验收；`oled_texture.py`、`studio.py`、`export_glb.py`、`render_trailer.py` 制作视觉资产。 |
| [export/](../export/) | `step/` 存打印件与整机，`stl/` 存打印网格，`ref/` 存电子参考网格与材质分区，顶层 JSON 存校验结果。 |
| [renders/](../renders/) | 已保存的 blend、装配与细节 PNG、README 预览 WebP、短片与海报。 |
| [web/](../web/) | Vite 项目；`public/models/` 存 GLB，`src/data/` 存零件与引脚数据，`src/` 实现场景、材质、示波器、交互与线束。 |
| [firmware/](../firmware/) | 基线为 `main.py` 和 `protocol.md`；In-Flight v2 新增独立首亮脚本，见 ADR-004。 |
| [companion/](../companion/) | `app.py` 提供 CLI；采样、协议、串口、显示渲染与 Tk 仿真各自独立。In-Flight v2 的 OS 动作、配置和探针见 ADR-005。 |
| [tests/](../tests/) | CPython 模拟固件同步、遥测、串口、协议、显示与桌面仿真测试。 |
| [.github/workflows/](../.github/workflows/) | `pages.yml` 构建与发布静态展厅。 |

## 验证成熟度

| 子系统 | 已完成的数字验收 | 仍需实物或目标环境确认 |
| --- | --- | --- |
| 机械 | 双表示下 180 项零干涉；七个打印网格均通过边双面检查。 | 首件复量主板与 USB-C 胶头、滚轮行程和线束避空。热塑件试热熔嵌件；光固化树脂试冷装加胶，记录收缩、涂层和紧固后的配合。 |
| 屏与面板 | 共享状态机、模拟输入、240 × 240 绘图与四种上位机画面。 | 首亮核对 ST7789 的 CASET/RASET 偏移与 MADCTL 的 RGB/BGR 位；逐项试 EC11 转向、按键、拨杆与灯板。 |
| USB CDC | 行长与错误恢复、模拟重连、3000/3001 ms 边界已有测试。 | 用真实 USB-C 数据线测 5–10 Hz 持续吞吐、断连回退及恢复。 |
| Windows OS 动作 | 基线 47 项模拟测试；In-Flight v2 约定以 Dry-Run 验收动作映射与幂等性。 | 升级合入后在目标设备测实际麦克风、扬声器静音、音量步进及热键响应。 |
| 展厅与短片 | 有发布资产及预热后动画测量；重叠区间见 ADR-002。 | 3D 导线只表达接线关系，弯曲半径、焊点空间和合盖挤压需实物试装。 |

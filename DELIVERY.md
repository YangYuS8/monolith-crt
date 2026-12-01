# Monolith CRT · Layout 2A 交付记录

[打开装配主视图](renders/01_hero_2a.png) · [打开可编辑 Blender 工程](renders/monolith_crt_2a.blend) · [打开整机 STEP](export/step/assembly.step) · [打开采购、接线与装机手册](README.md)

## CAD 验收

build123d 0.13.0 在毫米坐标下建立七个独立打印实体及六组电子参考件。原生实体和回读的七份独立 STEP 各检查一次，STEP 复检中的六组电子件取自重新打开的整机 STEP。每个打印件均有效、闭合、仅含一个实体，体积为正。七个二进制 STL 按共享端点统计，每条边均连接两个三角面。[逐对原始记录](export/cad_verification.json)

| 检查 | 原生 CAD | 回读 STEP |
|---|---:|---:|
| 打印件互检 | 21 对，全部 0.0 mm³ | 21 对，全部 0.0 mm³ |
| 打印件与电子件 | 42 对，全部 0.0 mm³ | 42 对，全部 0.0 mm³ |
| 不同电子模块互检 | 15 对，全部 0.0 mm³ | 15 对，全部 0.0 mm³ |
| 护盖 0°、−10°、−25°、−45°、−75°、−90°、−113° | 7 个位置，全部 0.0 mm³ | 7 个位置，全部 0.0 mm³ |
| 滚轮向内按压 0.7 mm 的端点 | 0.0 mm³ | 0.0 mm³ |
| 后盖法向 Ø2.38 mm 通规穿过 Ø2.4 mm 螺钉孔 | 4 孔，全部 0.0 mm³ | 4 孔，全部 0.0 mm³ |

两轮合计 156 项静态配对及 24 项姿态、通规检查，最大交集 **0.0 mm³**。计算先排除互不相交的包围盒，再对可能相交的实体执行三维布尔求交。姿态项检查表列角度和端点。

| 打印件 | 装配坐标下的 X × Y × Z（mm） | 体积（mm³） |
|---|---:|---:|
| shell_left_smoked | 43.70 × 27.25 × 56.00 | 12243.94 |
| shell_right_main | 54.00 × 32.75 × 61.50 | 14282.56 |
| shell_back_plate | 96.00 × 27.00 × 56.00 | 13405.27 |
| thumbwheel | 6.50 × 23.99 × 23.99 | 2637.86 |
| toggle_guard_orange | 13.74 × 8.40 × 12.66 | 322.24 |
| key_1_ridged | 11.40 × 10.70 × 4.95 | 423.25 |
| key_2_dotted | 11.40 × 10.70 × 4.95 | 417.23 |

96 × 30 × 56 mm 作为主壳尺寸。前罩突出 5.5 mm；按第 1 帧的掀盖位置量整机 STEP，总包络约 **96.00 × 35.50 × 69.25 mm**。滚轮齿顶设计圆 Ø24 mm，表中 23.99 mm 是渐变齿形在装配轴向上的投影。

## 图像和动画

桌面 Blender 5.3.0 实时会话通过 Blender MCP 导入 13 个 STL，缩放 0.001 并应用物体变换。工作场景包含 Printed_Parts、Electronics_Ref、Hardware_Details 和 Studio_Rig。Cycles 使用 96 采样、OpenImageDenoise、AgX Medium High Contrast，四张 PNG 均为 1600 × 1200。屏纹已打包进 blend。按空格播放 1–60 帧，Hero 相机随三轴拆解展开视野。

| 视角 | 仓库路径 |
|---|---|
| [装配 Hero](renders/01_hero_2a.png) | `renders/01_hero_2a.png` |
| [顶部交互区](renders/02_top_deck_detail.png) | `renders/02_top_deck_detail.png` |
| [后盖与 USB-C](renders/03_rear_usbc_and_left.png) | `renders/03_rear_usbc_and_left.png` |
| [爆炸装配](renders/04_exploded_2a.png) | `renders/04_exploded_2a.png` |

主板和屏幕使用定妆指定的标称尺寸。实板型号、USB-C 胶头、灯板线束、铜嵌件压装与实际打印收缩仍需首件打样。固件已通过语法检查和模拟外设运行，模拟中检验了屏幕刷新、滚轮按压换页、Key1 短按、Key2 长按和拨杆静音状态。物理点亮及主机端 HID 音量联动尚未实测。

## 完整文件索引

- 根目录含 `README.md`、`DELIVERY.md`、`requirements.txt`、`.gitignore`。
- 定妆与屏纹为 `docs/reference_concept_2a.jpg`、`assets/oled_ui.png`。
- 源码为 `src/params.py`、`src/geometry.py`、`src/parts.py`、`src/electronics.py`、`src/build_all.py`、`src/verify_cad.py`、`src/oled_texture.py`、`src/studio.py`。
- 板上程序为 `firmware/main.py`，校验报告为 `export/cad_verification.json`。
- `export/step/` 含 `assembly.step`、`shell_left_smoked.step`、`shell_right_main.step`、`shell_back_plate.step`、`thumbwheel.step`、`toggle_guard_orange.step`、`key_1_ridged.step`、`key_2_dotted.step`。
- `export/stl/` 含 `shell_left_smoked.stl`、`shell_right_main.stl`、`shell_back_plate.stl`、`thumbwheel.stl`、`toggle_guard_orange.stl`、`key_1_ridged.stl`、`key_2_dotted.stl`。
- `export/ref/` 含 `esp32s3_board.stl`、`st7789_display_1_54.stl`、`ec11_encoder.stl`、`mts102_toggle.stl`、`tact_switches_2x.stl`、`ws2812_backlight.stl` 和渲染材质分区 `materials.json`。
- `renders/` 含上表四张 PNG 和 `monolith_crt_2a.blend`。

# Monolith CRT · Layout 2A 协作指南

这是 MIT 开源的 ESP32-S3 桌面 AI 状态控制台。机械、展厅与板上程序共用 Layout 2A 定妆参考。采购、接线与首件装配从 README 开始。[GitHub 仓库](https://github.com/YangYuS8/monolith-crt) · [3D 交互展厅](https://yangyus8.top/monolith-crt/) · [定妆图](docs/reference_concept_2a.jpg) · [装机手册](README.md)

## 修改前先定位真实来源

| 要改什么 | 去哪里改、用什么核对 |
| --- | --- |
| 机械包络、坐标、公差 | [src/params.py](src/params.py) 定义毫米参数和零件 ID；打印件和电子参考件分别由 [parts.py](src/parts.py) 与 [electronics.py](src/electronics.py) 构造。 |
| 几何验收 | [export/cad_verification.json](export/cad_verification.json) 保存逐项结果。[build_all.py](src/build_all.py) 生成模型并调用校验，[verify_cad.py](src/verify_cad.py) 可独立重建原生实体、回读 STEP 和检查 STL。 |
| GPIO 与硬件接线 | [README 接线表](README.md#一根一根接线) 给出端子、供电和无源件；[firmware/main.py](firmware/main.py) 的 `PINS` 是运行时分配。改动引脚时同步展厅接线表。 |
| USB CDC 帧与端点行为 | [firmware/protocol.md](firmware/protocol.md) 定义 v1；[firmware/main.py](firmware/main.py) 实现 `LineReader`、`validate` 和看门狗；[companion/protocol.py](companion/protocol.py) 复用解析器并编码出站帧。 |
| 展厅零件、接线与材质 | [parts.json](web/src/data/parts.json) 随 GLB 从 [export_glb.py](src/export_glb.py) 导出，含材质规格、预算、尺寸及位移；[data/wiring.ts](web/src/data/wiring.ts) 定义端子、线色与映射；[materials.ts](web/src/materials.ts) 决定表面实际渲染效果。 |
| 架构、接口与验证边界 | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) 记录五项决策、当前契约和随实体控制升级 PR 合入的 In-Flight v2 契约。 |

## 必须保持的约束

- **CAD** 中只建打印实体与电子件包络。柔性飞线留给展厅的 [wiring.ts](web/src/wiring.ts) 动态绘制，避免把线束烘进 STEP、STL 或 GLB 后阻碍打印与分解。修改 `src/params.py`、`src/parts.py` 或 `src/electronics.py` 后运行下方两条 CAD 命令。验收要求 180 项交集均为 0.0 mm³，七件均闭合、有效、单实体、正体积，七份 STL 的每条边恰好连接两个面。
- **Blender** 导出 GLB 和渲染短片均从已保存场景开启独立后台进程。禁止连接桌面 Blender MCP（`localhost:9876`）或覆盖保存 `renders/monolith_crt_2a.blend`。视频用 Blender 内置 `FFMPEG` 编码，环境中可能没有外部 `ffmpeg`。
- **展厅** 保持 [Vite](web/vite.config.ts) 的 `base: './'`、相对资源路径与零外部 CDN。棚拍环境使用 Three.js 程序化 `RoomEnvironment`。接线透视 `[W]` 默认关闭；曲线动画就地更新预分配的缓冲，预热后往返分解不得新建或泄漏 WebGL buffer。
- **固件** 保持 `firmware/main.py` 单文件、零第三方 MicroPython 依赖，允许 CPython 在模拟环境导入并运行 pytest。协议每行含换行最多 256 **字节**。超过 3000 ms 无有效遥测时回到 `DEMO`，保留物理拨杆位置。
- **宿主机** 在基线中只采样和模拟。In-Flight v2 接入 Windows 音频与热键后，pytest 和 `--snapshot-dir` 必须使用 Dry-Run 后端，禁止写宿主机麦克风、音量或发送真实按键。Orca 探针异步、无弹窗、限频并设硬超时，失败回退到进程采样。
- **文档与推送** 保持 README 的预览插图为轻量 `.webp`。SSH 22 受限时使用 HTTPS 远端与 `!gh auth git-credential`。已登录 gh 且具备相应权限时，可用下列命令推送，包含工作流变更时也可绕过旧系统凭据缓存。

```powershell
git -c credential.helper= -c "credential.helper=!gh auth git-credential" push -u origin HEAD
```

## 本地验收命令

以下各组均从仓库根目录的 PowerShell 开始。Python 使用带 Tcl/Tk 的 3.11；首次可按下列命令创建环境，已有环境可直接安装对应子系统的依赖。

```powershell
uv venv --python 3.11 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt -r companion/requirements.txt
```

**CAD 重建与独立复检**（会更新 `export/` 下交付物）

```powershell
.\.venv\Scripts\python.exe src/build_all.py
.\.venv\Scripts\python.exe src/verify_cad.py
```

**Blender 5.3 后台导出与渲染**（需将 Blender 加入 PATH；短片需 OptiX 或 CUDA GPU）。首条写 GLB 和零件 JSON，次条写 MP4。

```powershell
blender --background renders/monolith_crt_2a.blend --python-exit-code 1 --python src/export_glb.py
blender --background renders/monolith_crt_2a.blend --python-exit-code 1 --python src/render_trailer.py
```

**Web 类型检查与生产构建**（Pages 使用 Node 20）

```powershell
Push-Location web
npm ci
npm run typecheck
npm run build
Pop-Location
```

**上位机与固件模拟**（四种画面使用同一组演示样本，PNG 写入临时目录）

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m companion.app --demo --snapshot-dir "$env:TEMP/monolith-crt-snapshots"
```

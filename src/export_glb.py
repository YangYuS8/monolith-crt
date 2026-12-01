"""Export the saved studio assembly in a disposable Blender background session."""
import json
import runpy
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
P = runpy.run_path(str(ROOT / "src/params.py"))
WEB = ROOT / "web"
IDS = P["PRINTED"] + P["REFS"]
PRINT_BUDGET = "¥80–220 / 七件树脂打样合计"
# Specs and reference budgets follow the repository procurement and assembly guide.
CATALOG = [
    ("烟透左舱", "保护主板，透过前窗观察电路和舱灯。", "透明黑树脂 · 2.2 mm 壁厚，前窗抛光", PRINT_BUDGET),
    ("主机壳体", "整合屏罩、滚轮开口和顶板导向槽。", "高韧树脂 · 细哑面，保留遮光罩边缘", PRINT_BUDGET),
    ("后置服务盖", "连同底托支撑整机，四枚 M2 螺钉固定。", "PA12 或韧性树脂 · 脚垫槽朝下", PRINT_BUDGET),
    ("侧置滚轮", "通过 D 形孔驱动 EC11 编码器。", "韧性树脂 · 80 齿，D 孔避漆", PRINT_BUDGET),
    ("安全保护盖", "双耳绕顶板销轴翻开，露出静音拨杆。", "信号橙韧性树脂 · 1.3 mm 耳壁", PRINT_BUDGET),
    ("横纹键帽", "横向脊纹为第一枚轻触开关提供触觉定位。", "哑光韧性树脂 · 横纹朝上", PRINT_BUDGET),
    ("点阵键帽", "点阵键面区分第二路输入，裙边限制行程。", "哑光韧性树脂 · 单边余量 0.35 mm", PRINT_BUDGET),
    ("ESP32-S3 主板", "左舱控制核心，处理旋钮、屏幕与灯光信号。", "LOLIN S3 MINI · Type-C · 参考 PCB 34 × 26 mm", "¥25–45 / 块"),
    ("ST7789 显示屏", "嵌入前罩，显示示波与遥测画面。", "1.54″ IPS · 240 × 240 · SPI", "¥20–50 / 块"),
    ("EC11 编码器", "读取滚轮增量和轴向按压。", "Ø6 mm D 轴 · 0.7 mm 按压避空", "¥4–15 / 只"),
    ("MTS-102 拨杆", "保持式拨杆切换设备静音状态。", "SPDT ON-ON · M6 套筒 · 三脚", "¥2–6 / 只"),
    ("双轻触开关", "接收两个键帽的独立输入。", "6 × 6 × 5 mm · 四脚直插 × 2", "¥0.60–2 / 两只"),
    ("WS2812 舱灯", "点亮烟透主板舱，指示设备状态。", "WS2812B · 5050 RGB · 5 V", "¥1–5 / 块"),
]


def gltf_xyz(point):
    return [round(v, 8) for v in (point[0], point[2], -point[1])]


def sample(frame):
    bpy.context.scene.frame_set(frame)
    return {name: bpy.data.objects[name].matrix_world.translation.copy() for name in IDS}


def export():
    native = json.loads((ROOT / "export/cad_verification.json").read_text())["native"]
    start, end = sample(1), sample(60)
    bpy.context.scene.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    records = []
    for name, (label, role, spec, price) in zip(IDS, CATALOG, strict=True):
        obj = bpy.data.objects[name]
        for mesh in [obj, *obj.children_recursive]:
            if mesh.type in {"MESH", "CURVE", "FONT"}:
                mesh.select_set(True)
                # STL already carries the CAD fillets. Extra offline-render bevels
                # multiply flat, microscopic triangles without changing the silhouette.
                mesh.modifiers.clear()
        cad = native["parts"].get(name)
        pairs = [v for k, v in native["intersections_mm3"].items() if name in k.split(" / ")]
        assert len(pairs) == len(IDS) - 1
        records.append(dict(
            id=name, label=label, role=role, spec=spec, price=price,
            printed=cad is not None, assembled=gltf_xyz(start[name]),
            delta=gltf_xyz(end[name] - start[name]),
            dimensions=cad["bbox_mm"] if cad else [round(v * 1000, 4) for v in obj.dimensions],
            volume=cad["volume_mm3"] if cad else None,
            zeroInterference=all(v == 0 for v in pairs), checkedPairs=len(pairs),
        ))

    # Give just the toggle lever its own primitive for hinge articulation in Three.js.
    switch = bpy.data.objects["mts102_toggle"]
    lever = bpy.data.materials["steel"].copy()
    lever.name = "toggle_lever"
    switch.data.materials.append(lever)
    lever_index = len(switch.data.materials) - 1
    # Disconnected rod: walk its vertices starting at the tallest point.
    adjacent = [[] for _ in switch.data.vertices]
    for edge in switch.data.edges:
        a, b = edge.vertices
        adjacent[a].append(b)
        adjacent[b].append(a)
    pending = [max(switch.data.vertices, key=lambda v: v.co.z).index]
    visited = set(pending)
    while pending:
        neighbors = set(adjacent[pending.pop()]) - visited
        visited.update(neighbors)
        pending.extend(neighbors)
    for face in switch.data.polygons:
        if face.vertices[0] in visited:
            face.material_index = lever_index

    path = WEB / "public/models/monolith_crt_2a.glb"
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True,
        export_animations=False, export_apply=True, export_yup=True,
    )
    if path.stat().st_size >= 6_000_000:
        raise ValueError(f"Unexpectedly large GLB: {path.stat().st_size} bytes")
    metadata = WEB / "src/data/parts.json"
    metadata.parent.mkdir(parents=True, exist_ok=True)
    metadata.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    export()

"""Run in the open Blender 5.3 scene. Set PROJECT before exec, then call build()."""

import bpy, json, math
from pathlib import Path
from mathutils import Vector
from types import SimpleNamespace

root = Path(globals()["PROJECT"])
# Read scalar CAD parameters without importing the venv's OpenCascade libraries.
scope = {"__file__": str(root / "src/params.py")}
exec((root / "src/params.py").read_text(encoding="utf-8-sig"), scope)
p = SimpleNamespace(**scope)
mm = 0.001


def xyz(coords):
    return Vector(coords) * mm


def collection(n):
    c = bpy.data.collections.new(n)
    bpy.context.scene.collection.children.link(c)
    return c


def move(ob, c):
    for old in list(ob.users_collection):
        old.objects.unlink(ob)
    c.objects.link(ob)
    return ob


def material(name, color, rough, metal=0, trans=0, emission=0, grain=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    tree = m.node_tree
    bs = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    for k, v in {
        "Base Color": (*color, 1),
        "Metallic": metal,
        "Roughness": rough,
        "Transmission Weight": trans,
        "IOR": 1.58,
        "Emission Color": (*color, 1),
        "Emission Strength": emission,
        "Anisotropic": 0.35 * metal,
    }.items():
        bs.inputs[k].default_value = v
    if grain:
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 460
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value = 0.000008
        bump.inputs["Strength"].default_value = grain
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        tree.links.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def screen_mat():
    m = material("IPS • coated phosphor", (0.015, 0.019, 0.021), 0.26)
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(root / "assets/oled_ui.png"))
    tex.image.pack()
    nt.links.new(tex.outputs[0], bs.inputs["Base Color"])
    nt.links.new(tex.outputs[0], bs.inputs["Emission Color"])
    bs.inputs["Emission Strength"].default_value = 1.05
    return m


def imported(file, col):
    bpy.ops.wm.stl_import(filepath=str(file), global_scale=mm)
    ob = bpy.context.object
    ob.name = file.stem
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    move(ob, col)
    return ob


def soften(ob, width):
    mod = ob.modifiers.new("Edge glints", "BEVEL")
    mod.width = width * mm
    mod.segments = 3
    mod.harden_normals = True
    norm = ob.modifiers.new("Face-weighted normals", "WEIGHTED_NORMAL")
    norm.keep_sharp = True


def markings(text, name, size, at, mat, parent):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = text
    curve.size = size * mm
    curve.space_character = 1.14
    ob = bpy.data.objects.new(name, curve)
    hardware.objects.link(ob)
    ob.parent = parent
    ob.location = xyz(at)
    ob.rotation_euler[0] = math.pi / 2
    curve.materials.append(mat)
    return ob


def hardware_cyl(name, location, radius, depth, mat, parent):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=48,
        radius=radius * mm,
        depth=depth * mm,
        location=xyz(location),
        rotation=(math.pi / 2, 0, 0),
    )
    ob = move(bpy.context.object, hardware)
    ob.name = name
    ob.parent = parent
    ob.data.materials.append(mat)
    soften(ob, 0.07)
    return ob


def line(name, points, radius, mat, parent):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius * mm
    curve.bevel_resolution = 3
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for bp, co in zip(spline.bezier_points, points):
        bp.co = xyz(co)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    ob = bpy.data.objects.new(name, curve)
    hardware.objects.link(ob)
    ob.parent = parent
    curve.materials.append(mat)
    return ob


def aim(ob, target):
    ob.rotation_euler = (xyz(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


def area(name, at, target, power, size, color):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = power * 0.10
    light.shape = "DISK"
    light.size = size * mm
    light.color = color
    ob = bpy.data.objects.new(name, light)
    studio.objects.link(ob)
    ob.location = xyz(at)
    aim(ob, target)
    return ob


def camera(name, target, direction, width):
    cam = bpy.data.cameras.new(name)
    cam.type = "ORTHO"
    cam.ortho_scale = width * mm
    cam.clip_start = 0.0002
    ob = bpy.data.objects.new(name, cam)
    studio.objects.link(ob)
    ob.location = xyz(target) + xyz(direction)
    aim(ob, target)
    return ob


def build():
    global hardware, studio, cameras, scene, objects
    scene = bpy.context.scene
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    bpy.data.orphans_purge(do_recursive=True)
    prints = collection("Printed_Parts")
    refs = collection("Electronics_Ref")
    hardware = collection("Hardware_Details")
    studio = collection("Studio_Rig")
    pal = {
        name: material(name, *args)
        for name, args in {
            "smoke": ((0.59, 0.55, 0.50), 0.15, 0, 0.875, 0, 0.035),
            "graphite": ((0.105, 0.092, 0.082), 0.34, 0.16, 0, 0, 0.16),
            "rear": ((0.042, 0.044, 0.046), 0.37, 0.15, 0, 0, 0.14),
            "steel": ((0.54, 0.53, 0.50), 0.27, 0.93, 0, 0, 0.08),
            "shield": ((0.52, 0.53, 0.51), 0.4, 0.75, 0, 0, 0.08),
            "key": ((0.064, 0.066, 0.071), 0.32, 0.28),
            "signal": ((0.95, 0.148, 0.009), 0.32, 0.05),
            "pcb": ((0.013, 0.020, 0.019), 0.41, 0.20),
            "gold": ((0.85, 0.52, 0.14), 0.24, 0.85),
            "tin": ((0.45, 0.46, 0.44), 0.32, 0.87),
            "dark": ((0.016, 0.018, 0.021), 0.38),
            "ic": ((0.032, 0.035, 0.037), 0.36),
            "ceramic": ((0.32, 0.22, 0.14), 0.4),
            "glass": ((0.012, 0.022, 0.023), 0.17, 0.18),
            "amber": ((1, 0.31, 0.047), 0.25, 0, 0, 3),
            "ivory": ((0.56, 0.53, 0.45), 0.42),
            "ink": ((0.67, 0.66, 0.57), 0.43),
        }.items()
    }
    pal["screen"] = screen_mat()
    # Polished mould faces remain readable through a lightly etched outer skin.
    tree = pal["smoke"].node_tree
    base = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
    glass = tree.nodes.new("ShaderNodeBsdfGlass")
    glass.inputs["Color"].default_value = (0.88, 0.86, 0.82, 1)
    glass.inputs["IOR"].default_value = 1.58
    glass.inputs["Roughness"].default_value = 0.035
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.76
    tree.links.new(base.outputs[0], mix.inputs[1])
    tree.links.new(glass.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs["Surface"])
    objects = {}
    for n, m in zip(
        p.PRINTED, ["smoke", "graphite", "rear", "steel", "signal", "key", "key"]
    ):
        ob = imported(root / "export/stl" / f"{n}.stl", prints)
        objects[n] = ob
        ob.data.materials.append(pal[m])
        soften(ob, 0.22 if m in ("graphite", "smoke") else 0.11)
    manifest = json.loads((root / "export/ref/materials.json").read_text())
    for n, components in manifest.items():
        ob = imported(root / "export/ref" / f"{n}.stl", refs)
        objects[n] = ob
        tags = list(dict.fromkeys(t for t, _, _ in components))
        for t in tags:
            ob.data.materials.append(pal[t])
        components.sort(
            key=lambda c: math.prod(max(b - a, 0.001) for a, b in zip(c[1], c[2]))
        )
        uv = ob.data.uv_layers.new() if n == p.REFS[1] else None
        for face in ob.data.polygons:
            corners = [ob.data.vertices[i].co / mm for i in face.vertices]
            for tag, lo, hi in components:
                if all(
                    all(a - 0.001 <= v <= b + 0.001 for v, a, b in zip(pos, lo, hi))
                    for pos in corners
                ):
                    face.material_index = tags.index(tag)
                    break
            if uv:
                for li in face.loop_indices:
                    v = ob.data.vertices[ob.data.loops[li].vertex_index].co / mm
                    uv.data[li].uv = (
                        (v.x - p.TFT_X) / p.ACTIVE + 0.5,
                        (v.z - p.TFT_Z) / p.ACTIVE + 0.5,
                    )
        if n != p.REFS[1]:
            soften(ob, 0.09)
    esp = objects[p.REFS[0]]
    for text, size, x, z in [
        ("ESP32-S3", 2.7, p.ESP_X - 5, p.ESP_Z + 0.6),
        ("DUAL CORE  /  RF", 1.1, p.ESP_X - 5, p.ESP_Z - 2.3),
    ]:
        markings(
            text,
            text,
            size,
            (x, p.ESP_Y - p.PCB_T / 2 - p.SHIELD_T - 0.04, z),
            pal["dark"],
            esp,
        )
    for i in range(12):
        for side in (-1, 1):
            x = p.ESP_X + (i - 5.5) * p.PITCH
            z = p.ESP_Z + side * (p.ESP_H / 2 - 2.7)
            line(
                "ENIG • fanout",
                [
                    (x, p.ESP_Y - 0.83, z),
                    (x, p.ESP_Y - 0.83, z - side * 0.6),
                    (x + 0.6, p.ESP_Y - 0.83, z - side * 1.2),
                ],
                0.06,
                pal["gold"],
                esp,
            )
    for i in range(4):
        markings(
            "U" + str(i + 1),
            "Component legend",
            0.85,
            (p.ESP_X - 15.3, p.ESP_Y - 0.86, p.ESP_Z + (i - 1.5) * 4.8 + 1.65),
            pal["ink"],
            esp,
        )
    for i, label in enumerate(("3V", "EN", "IO", "TX", "RX", "G")):
        markings(
            label,
            "Header legend",
            0.8,
            (p.ESP_X - 14 + i * 5.0, p.ESP_Y - 0.86, p.ESP_Z - 10.7),
            pal["ink"],
            esp,
        )
    for i in range(3):
        line(
            "Harness • loomed",
            [
                (36 + i * 0.5, 10, 32 - i),
                (38 + i * 0.65, 11, 26 - i),
                (39 + i * 0.5, 15, 22 - i),
                (33 + i * 0.6, 17, 18 - i),
            ],
            0.43,
            pal["dark"],
            esp,
        )
    # A continuous machined screw profile with a recessed six-sided drive.
    screws = []
    for x in p.BOSS_X:
        for z in p.BOSS_Z:
            rings = [
                (-6, 0.94, False),
                (-1.05, 0.94, False),
                (-0.06, 1.94, False),
                (-0.06, 0.8, True),
                (-0.62, 0.8, True),
            ]
            verts = []
            for dy, r, hexagonal in rings:
                for i in range(48):
                    a = math.tau * i / 48
                    rad = (
                        r
                        * math.cos(math.pi / 6)
                        / math.cos((a % (math.pi / 3)) - math.pi / 6)
                        if hexagonal
                        else r
                    )
                    verts.append(
                        xyz((x + rad * math.cos(a), p.D + dy, z + rad * math.sin(a)))
                    )
            faces = [tuple(range(48))]
            for j in range(len(rings) - 1):
                for i in range(48):
                    k = (i + 1) % 48
                    faces.append(
                        (48 * j + i, 48 * (j + 1) + i, 48 * (j + 1) + k, 48 * j + k)
                    )
            faces.append(tuple(reversed(range(192, 240))))
            mesh = bpy.data.meshes.new("M2 countersunk socket")
            mesh.from_pydata(verts, [], faces)
            ob = bpy.data.objects.new("M2 × 6 • service screw", mesh)
            hardware.objects.link(ob)
            mesh.materials.append(pal["steel"])
            mesh.materials.append(pal["dark"])
            mesh.polygons[-1].material_index = 1
            ob.parent = objects[p.PRINTED[2]]
            screws.append(ob)
            # Hollow insert at the mouth of each pilot hole.
            bpy.ops.mesh.primitive_torus_add(
                location=xyz((x, p.D - p.BACK - p.CLEARANCE - 0.24, z)),
                rotation=(math.pi / 2, 0, 0),
                major_radius=0.00123,
                minor_radius=0.00027,
            )
            insert = move(bpy.context.object, hardware)
            insert.name = "M2 • brass insert mouth"
            insert.parent = objects[p.PRINTED[0 if x < p.SEAM else 1]]
            insert.data.materials.append(pal["gold"])
    hardware_cyl(
        "Guard • hinge pin",
        (p.HINGE_X, p.DECK_Y, p.HINGE_Z),
        0.76,
        p.GUARD_W + 4,
        pal["steel"],
        objects[p.PRINTED[1]],
    )
    # Seamless cove, satin graphite floor.
    profile = (
        [(-550, -0.08), (280, -0.08)]
        + [
            (
                280 + 80 * math.sin(i * math.pi / 32),
                80 - 80 * math.cos(i * math.pi / 32) - 0.08,
            )
            for i in range(1, 17)
        ]
        + [(360, 400)]
    )
    verts = [xyz((x, y, z)) for y, z in profile for x in (-600, 600)]
    mesh = bpy.data.meshes.new("Cyclorama")
    mesh.from_pydata(
        verts,
        [],
        [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(profile) - 1)],
    )
    cove = bpy.data.objects.new("Continuous studio sweep", mesh)
    studio.objects.link(cove)
    mesh.materials.append(
        material("Graphite sweep", (0.033, 0.041, 0.048), 0.82, grain=0.22)
    )
    nt = mesh.materials[0].node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(coord.outputs["Object"], noise.inputs[0])
    noise.inputs["Scale"].default_value = 1300
    noise.inputs["Detail"].default_value = 3
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.009, 0.014, 0.019, 1)
    ramp.color_ramp.elements[1].color = (0.065, 0.074, 0.083, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs[0])
    nt.links.new(
        ramp.outputs[0],
        next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"],
    )
    for poly in mesh.polygons:
        poly.use_smooth = True
    area("01 • overhead silk", (21, -65, 153), (46, 9, 30), 1.6, 105, (1, 0.86, 0.72))
    area("02 • edge strip", (150, 25, 100), (70, 9, 30), 2, 76, (0.8, 0.89, 1))
    area("03 • front bounce", (-76, -94, 62), (28, 8, 28), 0.9, 90, (0.84, 0.91, 1))
    area("04 • warm kicker", (-7, 68, 82), (28, 9, 25), 1.1, 64, (1, 0.78, 0.54))
    area("05 • rear silk", (30, 113, 100), (45, 20, 25), 0.35, 100, (0.89, 0.92, 1))
    glow = area(
        "PCB • soft return", (20, 3.1, 30), (20, 13, 30), 0.16, 30, (1, 0.92, 0.81)
    )
    glow.data.shape = "RECTANGLE"
    glow.data.size_y = 0.032
    glow.visible_camera = False
    glow.visible_transmission = False
    glow.parent = esp
    led = area(
        "PCB • amber halo",
        (p.LED_X, 16, p.LED_Z),
        (37, 14, 38),
        0.013,
        7,
        (1, 0.29, 0.06),
    )
    led.parent = objects[p.REFS[-1]]
    fill = area(
        "Exploded • overhead fill",
        (35, -28, 155),
        (55, 28, 69),
        2.2,
        120,
        (0.9, 0.93, 1),
    )
    fill.data.keyframe_insert(data_path="energy", frame=60)
    fill.data.energy = 0
    fill.data.keyframe_insert(data_path="energy", frame=1)
    world = bpy.data.worlds.new("Softbox ambient")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.45, 0.48, 0.55, 1)
    bg.inputs[1].default_value = 0.28
    cameras = [
        camera("Hero • assembly", (46, 10, 29), (-88, -190, 94), 127),
        camera("Deck • tactile controls", (67, 12, 53), (-42, -112, 118), 78),
        camera("Rear • service panel", (45, 15, 27), (-142, 175, 84), 128),
        camera("Exploded • layers", (46, 21, 47), (-77, -190, 95), 241),
    ]
    hero, wide = cameras[0], cameras[-1]
    for frame, source in ((1, hero), (60, wide)):
        hero.location = source.location.copy()
        hero.rotation_euler = source.rotation_euler.copy()
        hero.data.ortho_scale = source.data.ortho_scale
        hero.keyframe_insert(data_path="location", frame=frame)
        hero.keyframe_insert(data_path="rotation_euler", frame=frame)
        hero.data.keyframe_insert(data_path="ortho_scale", frame=frame)
    motion = dict(
        zip(
            p.PRINTED,
            [
                (-53, -20, 3),
                (0, 0, 0),
                (55, 70, 14),
                (36, -5, 5),
                (-7, -2, 42),
                (-1, 2, 31),
                (10, 3, 26),
            ],
        )
    )
    motion.update(
        dict(
            zip(
                p.REFS,
                [
                    (-26, 11, 32),
                    (-20, 39, 23),
                    (35, 28, 22),
                    (3, 2, 23),
                    (0, 12, 14),
                    (-35, 32, 38),
                ],
            )
        )
    )
    for n, delta in motion.items():
        ob = objects[n]
        ob.keyframe_insert(data_path="location", frame=1)
        ob.location += xyz(delta)
        ob.keyframe_insert(data_path="location", frame=60)
    for screw in screws:
        screw.keyframe_insert(data_path="location", frame=1)
        screw.location += xyz((0, 15, 0))
        screw.keyframe_insert(data_path="location", frame=60)
    scene.frame_start = 1
    scene.frame_end = 60
    scene.frame_set(1)
    scene.camera = cameras[0]
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.cycles.preview_samples = 32
    scene.cycles.use_preview_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 14
    scene.cycles.transmission_bounces = 10
    scene.cycles.transparent_max_bounces = 10
    pref = bpy.context.preferences.addons["cycles"].preferences
    try:
        pref.compute_device_type = "OPTIX"
        pref.refresh_devices()
        for d in pref.devices:
            d.use = d.type == "OPTIX"
        if any(d.use for d in pref.devices):
            scene.cycles.device = "GPU"
    except TypeError:
        pass
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    bpy.context.preferences.filepaths.save_version = 0
    for a in bpy.context.screen.areas:
        if a.type == "VIEW_3D":
            sp = a.spaces.active
            sp.clip_start = 0.0001
            sp.region_3d.view_perspective = "CAMERA"
            sp.region_3d.view_camera_zoom = 7
            sp.region_3d.view_location = xyz((46, 10, 29))
            sp.region_3d.view_distance = 0.16
            sp.overlay.show_overlays = False
            sp.shading.type = "RENDERED"
    bpy.ops.object.select_all(action="DESELECT")
    save()


def save():
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "renders/monolith_crt_2a.blend"))


files = ("01_hero_2a", "02_top_deck_detail", "03_rear_usbc_and_left", "04_exploded_2a")


def render(i, preview=False):
    scene.frame_set(60 if i == 3 else 1)
    scene.camera = cameras[i]
    bpy.data.lights["05 • rear silk"].energy = 0.17 if i == 2 else 0.035
    scene.render.resolution_percentage = 40 if preview else 100
    scene.cycles.samples = 12 if preview else 96
    scene.render.filepath = str(
        root / "renders" / ((files[i] + ".preview" if preview else files[i]) + ".png")
    )
    bpy.ops.render.render(write_still=True)
    scene.frame_set(1)
    scene.camera = cameras[0]
    bpy.data.lights["05 • rear silk"].energy = 0.035
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 96

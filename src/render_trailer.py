"""Headless Blender 5.3. Open renders/monolith_crt_2a.blend and run with -P.

Default output is the seven-second movie next to the blend file. Pass
-- --keyframes-dir <outside-project-directory> for five full-quality PNGs.
Reproduce the full-resolution poster with Pillow from that directory:

    Image.open("frame-205.png").convert("RGB").save(poster_path, quality=85, method=6)

Use renders/trailer_poster.webp for poster_path.
"""

import argparse
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


def mm(values):
    return Vector(values) * 0.001


def key(owner, path, value, frame):
    setattr(owner, path, value)
    owner.keyframe_insert(data_path=path, frame=frame)


def animate_assembly(scene):
    # Read the two authored poses before replacing their original 60-frame timing.
    roots = [
        o
        for group in ("Printed_Parts", "Electronics_Ref")
        for o in bpy.data.collections[group].objects
    ]
    screws = [
        o
        for o in bpy.data.collections["Hardware_Details"].objects
        if "service screw" in o.name
    ]
    scene.frame_set(60)
    exploded = {o.name: o.location.copy() for o in roots + screws}
    scene.frame_set(1)
    guard = bpy.data.objects["toggle_guard_orange"]
    pin = bpy.data.objects["Guard • hinge pin"]
    pivot = pin.location.copy()
    guard.data.transform(Matrix.Translation(-pivot))
    # A cut to released fasteners avoids pulling captive switch plates or key
    # skirts through the deck. The next shot tracks their free travel in air.
    clearance = {
        "shell_left_smoked": 0.65,
        "shell_right_main": 0,
        "shell_back_plate": 0.72,
        "thumbwheel": 0.78,
        "toggle_guard_orange": 0.4,
        "key_1_ridged": 0.55,
        "key_2_dotted": 0.60,
        "esp32s3_board": 0.15,
        "st7789_display_1_54": 0.78,
        "ec11_encoder": 0.53,
        "mts102_toggle": 0.78,
        "tact_switches_2x": 0.78,
        "ws2812_backlight": 0.43,
    }
    for o in roots + screws:
        o.animation_data_clear()
    # The STL has a -113 degree open pose baked into its vertices.
    for frame, angle in (
        (1, 113),
        (47, 113),
        (64, 38),
        (70, 38),
        (86, 113),
        (90, 113),
        (91, 0),
        (183, 0),
        (184, 113),
    ):
        key(guard, "rotation_euler", (0, math.radians(angle), 0), frame)
    for o in roots + screws:
        rest = pivot if o == guard else Vector((0, 0, 0))
        fraction = clearance.get(o.name, 0.4)
        for frame, travel, rise in (
            (1, 0, 0),
            (90, 0, 0),
            (91, fraction, 0),
            (153, 1, 4),
            (165, 1, 4),
            (183, fraction, 0),
            (184, 0, 0),
        ):
            lift = mm((0, 0, rise)) if o in roots else Vector((0, 0, 0))
            key(o, "location", rest + exploded[o.name] * travel + lift, frame)
        if o.name in ("shell_left_smoked", "shell_back_plate"):
            # Slide the bay along the seam and the back along the screw axis
            # for the last few millimetres of the mechanical closure.
            release = (-15, 0, 0) if o.name == "shell_left_smoked" else (0, 34, 0)
            is_back = o.name == "shell_back_plate"
            key(o, "location", rest, 80 if is_back else 86)
            if is_back:
                key(o, "location", mm(release), 86)
            key(o, "location", mm(release), 90)
            key(o, "location", mm(release), 184)
            if is_back:
                key(o, "location", mm(release), 190)
            key(o, "location", rest, 195 if is_back else 190)


def animate_camera(scene):
    camera = scene.camera
    camera.animation_data_clear()
    camera.data.animation_data_clear()
    aim = bpy.data.objects.new("Trailer optical target", None)
    scene.collection.objects.link(aim)
    track = camera.constraints.new("TRACK_TO")
    track.target = aim
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    # Each tuple gives the optical target, viewing offset and field width in mm.
    shots = [
        (1, (45, 10, 32), (-141, -160, 49), 160),
        (45, (49, 9, 32), (-25, -200, 83), 155),
        (46, (67, 13, 53), (46, -135, 119), 86),
        (68, (67, 13, 59), (22, -126, 128), 83),
        (90, (64, 12, 52), (-9, -143, 114), 94),
        (91, (50, 21, 46), (-48, -196, 87), 242),
        (153, (46, 21, 54), (-78, -190, 94), 284),
        (165, (46, 21, 54), (-85, -190, 94), 284),
        (183, (49, 18, 47), (-44, -196, 85), 242),
        (184, (46, 15, 35), (63, -201, 82), 179),
        (190, (47, 14, 35), (55, -201, 80), 171),
        (195, (49, 10, 33), (48, -201, 77), 153),
    ]
    for frame, target, offset, width in shots:
        direction = mm(offset)
        key(camera, "location", mm(target) + direction, frame)
        key(aim, "location", mm(target), frame)
        key(camera.data, "ortho_scale", width * 0.001, frame)


def animate_lighting():
    objects = bpy.data.objects
    rim = objects["04 • warm kicker"]
    for frame, x, energy in ((1, -65, 0.14), (26, -8, 0.25), (45, 36, 0.12)):
        pos = mm((x, 65, 85))
        key(rim, "location", pos, frame)
        key(
            rim,
            "rotation_euler",
            (mm((22, 12, 32)) - pos).to_track_quat("-Z", "Y").to_euler(),
            frame,
        )
        key(rim.data, "energy", energy, frame)
    fill = objects["Exploded • overhead fill"].data
    fill.animation_data_clear()
    for frame, power in (
        (1, 0.0),
        (45, 0.04),
        (90, 0.06),
        (119, 0.22),
        (165, 0.22),
        (184, 0.04),
        (195, 0.03),
    ):
        key(fill, "energy", power, frame)
    amber = (1, 0.31, 0.047)
    cyan = (0.12, 0.82, 1)
    halo = objects["PCB • amber halo"].data
    led = next(
        n
        for n in bpy.data.materials["amber"].node_tree.nodes
        if n.type == "BSDF_PRINCIPLED"
    )
    for frame, color, power in ((1, amber, 2.6), (24, cyan, 4), (45, amber, 3.3)):
        key(led.inputs["Emission Color"], "default_value", (*color, 1), frame)
        key(led.inputs["Emission Strength"], "default_value", power, frame)
        key(halo, "color", color, frame)
        key(halo, "energy", power * 0.0008, frame)


def setup(scene, samples):
    prefs = bpy.context.preferences
    prefs.edit.keyframe_new_interpolation_type = "BEZIER"
    prefs.edit.keyframe_new_handle_type = "AUTO_CLAMPED"
    prefs_gpu = prefs.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs_gpu.compute_device_type = backend
            prefs_gpu.refresh_devices()
        except TypeError:
            continue
        for gpu in prefs_gpu.devices:
            gpu.use = gpu.type == backend
        active = [gpu.name for gpu in prefs_gpu.devices if gpu.use]
        if active:
            print(f"Cycles {backend}: {active}, {samples} samples", flush=True)
            break
    else:
        raise RuntimeError("No OptiX or CUDA GPU available")
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_use_gpu = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.1
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = 100
    scene.render.fps, scene.render.fps_base = 30, 1
    scene.frame_start, scene.frame_end = 1, 210
    animate_assembly(scene)
    animate_camera(scene)
    animate_lighting()
    scene.frame_set(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keyframes-dir", type=Path)
    parser.add_argument(
        "--frames", nargs="+", type=int, default=[15, 65, 130, 175, 205]
    )
    parser.add_argument("--samples", type=int, choices=range(32, 65), default=48)
    args = parser.parse_args(
        sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    )
    folder = Path(bpy.data.filepath).resolve().parent
    scene = bpy.context.scene
    start = time.monotonic()
    setup(scene, args.samples)
    render = scene.render
    if args.keyframes_dir:
        dest = args.keyframes_dir.resolve()
        if dest.is_relative_to(folder.parent):
            raise ValueError("Store verification frames outside the repository")
        dest.mkdir(parents=True, exist_ok=True)
        render.image_settings.media_type = "IMAGE"
        render.image_settings.file_format = "PNG"
        for frame in args.frames:
            scene.frame_set(frame)
            render.filepath = str(dest / f"frame-{frame:03}.png")
            bpy.ops.render.render(write_still=True)
    else:
        render.image_settings.media_type = "VIDEO"
        render.image_settings.file_format = "FFMPEG"
        render.ffmpeg.format = "MPEG4"
        render.ffmpeg.codec = "H264"
        render.image_settings.color_depth = "8"
        render.ffmpeg.ffmpeg_preset = "GOOD"
        render.ffmpeg.audio_codec = "NONE"
        movie = folder / "monolith_crt_2a_trailer.mp4"
        render.filepath = str(movie)
        for quality in ("HIGH", "MEDIUM"):
            render.ffmpeg.constant_rate_factor = quality
            bpy.ops.render.render(animation=True)
            if movie.stat().st_size <= 14_000_000:
                break
        if not 500_000 < movie.stat().st_size < 15_000_000:
            raise RuntimeError("Encoded movie is outside delivery size limits")
    print(f"Render complete in {time.monotonic() - start:.2f}s", flush=True)


if __name__ == "__main__":
    main()

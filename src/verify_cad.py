"""Check all 78 unordered pairs, including electronics pairs, in each representation."""

from itertools import combinations
import json
import struct
from collections import Counter
from build123d import import_step, Pos, Rot
from geometry import cylinder
from params import (
    ROOT,
    PRINTED,
    REFS,
    HINGE_X,
    DECK_Y,
    HINGE_Z,
    GUARD_ANGLE,
    ENC_TRAVEL,
    BOSS_X,
    BOSS_Z,
    BACK,
    D,
    SCREW_D,
)


def common_volume(a, b, ba=None, bb=None):
    ba = ba if ba is not None else a.bounding_box()
    bb = bb if bb is not None else b.bounding_box()
    if any(
        hi < lo or end < start
        for start, hi, lo, end in zip(ba.min, ba.max, bb.min, bb.max)
    ):
        return 0.0
    common = a & b
    return sum(piece.volume for piece in common.solids()) if common else 0.0


def motion(parts, refs):
    pivot = Pos(HINGE_X, DECK_Y, HINGE_Z)
    obstacles = (
        list(parts[PRINTED[0]].solids())
        + list(parts[PRINTED[1]].solids())
        + list(refs["mts102_toggle"].solids())
    )
    checks = {}
    for angle in (0, -10, -25, -45, -75, -90, GUARD_ANGLE):
        guard = (
            pivot
            * Rot(0, angle - GUARD_ANGLE, 0)
            * pivot.inverse()
            * parts["toggle_guard_orange"]
        )
        checks[f"guard_at_{angle}_degrees"] = sum(
            common_volume(guard, other) for other in obstacles
        )
    pressed = Pos(-ENC_TRAVEL, 0, 0) * parts["thumbwheel"]
    checks["wheel_full_press"] = sum(
        common_volume(pressed, s)
        for s in [parts[PRINTED[1]], *refs["ec11_encoder"].solids()]
    )
    for x in BOSS_X:
        for z in BOSS_Z:
            gauge = cylinder(x, D - BACK / 2, z, SCREW_D - 0.02, BACK + 0.2, "Y")
            checks[f"rear_screw_gauge_{x}_{z}"] = common_volume(
                gauge, parts["shell_back_plate"]
            )
    return checks


def mesh_report(path):
    raw = path.read_bytes()
    (count,) = struct.unpack_from("<I", raw, 80)
    edges = Counter()
    for tri in struct.iter_unpack("<12fH", raw[84:]):
        v = [tri[i : i + 3] for i in (3, 6, 9)]
        for a, b in zip(v, v[1:] + v[:1]):
            edges[tuple(sorted((a, b)))] += 1
    return dict(
        triangles=count,
        all_edges_have_two_faces=bool(count and all(n == 2 for n in edges.values())),
    )


def inspect(parts, refs):
    models = {**parts, **refs}
    details = {}
    for name, part in parts.items():
        bb = part.bounding_box()
        details[name] = dict(
            valid=bool(part.is_valid),
            closed=all(s.wrapped.Closed() for s in part.shells()),
            solids=len(part.solids()),
            volume_mm3=part.volume,
            bbox_mm=list(bb.size),
        )
    checks = {}
    solids = {
        name: [(s, s.bounding_box()) for s in model.solids()]
        for name, model in models.items()
    }
    for a, b in combinations(models, 2):
        volume = 0.0
        for sa, ba in solids[a]:
            for sb, bb in solids[b]:
                volume += common_volume(sa, sb, ba, bb)
        checks[a + " / " + b] = volume
    poses = motion(parts, refs)
    return dict(
        parts=details,
        intersections_mm3=checks,
        motion_intersections_mm3=poses,
        passed=all(v == 0 for v in [*checks.values(), *poses.values()])
        and all(
            r["valid"] and r["closed"] and r["solids"] == 1 and r["volume_mm3"] > 0
            for r in details.values()
        ),
    )


def verify(parts, refs):
    out = ROOT / "export"
    native = inspect(parts, refs)
    reread = {n: import_step(out / "step" / f"{n}.step") for n in PRINTED}
    assembly = import_step(out / "step" / "assembly.step")
    assembly_parts = {child.label: child for child in assembly.children}
    if set(assembly_parts) != set(PRINTED + REFS):
        raise ValueError(list(assembly_parts))
    step = inspect(reread, {n: assembly_parts[n] for n in REFS})
    meshes = {n: mesh_report(out / "stl" / f"{n}.stl") for n in PRINTED}
    report = dict(
        unit="mm",
        native=native,
        step=step,
        stl=meshes,
        passed=native["passed"]
        and step["passed"]
        and all(m["all_edges_have_two_faces"] for m in meshes.values()),
    )
    (out / "cad_verification.json").write_text(json.dumps(report, indent=2))
    for n, r in [("native", native), ("step", step)]:
        print(
            n,
            {k: v for k, v in r["intersections_mm3"].items() if v},
            {
                k: v
                for k, v in r["parts"].items()
                if v["solids"] != 1 or not v["valid"] or not v["closed"]
            },
        )
    if not report["passed"]:
        raise SystemExit("Interference or invalid geometry")


if __name__ == "__main__":
    from parts import make_parts
    from electronics import groups, compounds

    verify(make_parts(), compounds(groups()))

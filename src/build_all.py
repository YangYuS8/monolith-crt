"""Run from any directory with the project venv."""

import json
from build123d import Compound, export_step, export_stl
from params import ROOT
from parts import make_parts
from electronics import groups, compounds
from verify_cad import verify


def main():
    out = ROOT / "export"
    for name in ("step", "stl", "ref"):
        (out / name).mkdir(parents=True, exist_ok=True)
    parts = make_parts()
    styled = groups()
    refs = compounds(styled)
    manifest = {}
    for name, shape in {**parts, **refs}.items():
        shape.label = name
        if name in parts:
            export_step(shape, out / "step" / f"{name}.step")
        else:
            manifest[name] = []
            for mat, solid in styled[name]:
                bb = solid.bounding_box()
                manifest[name].append([mat, list(bb.min), list(bb.max)])
        export_stl(
            shape,
            out / ("stl" if name in parts else "ref") / f"{name}.stl",
            tolerance=0.045,
            angular_tolerance=0.14,
        )
    (out / "ref" / "materials.json").write_text(
        json.dumps(manifest, separators=(",", ":"))
    )
    export_step(
        Compound(children=list(parts.values()) + list(refs.values())),
        out / "step" / "assembly.step",
    )
    verify(parts, refs)


if __name__ == "__main__":
    main()

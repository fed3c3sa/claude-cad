#!/usr/bin/env python3
"""measure.py - geometric report for a build123d model.

Loads a build123d model script and prints a JSON report with:
  * bounding box size (x, y, z) in mm, plus min/max corners
  * volume in mm^3 and cm^3
  * surface area in mm^2
  * center of mass (x, y, z) in mm
  * topology counts: solids / faces / edges / vertices

All values come from the exact OpenCASCADE B-rep where possible (volume, area,
center of mass), falling back to the tessellated mesh only if a kernel accessor
is unavailable.

Examples
--------
  uv run --python 3.12 --with build123d --with trimesh --with numpy \
      measure.py --script examples/bracket.py

  uv run --python 3.12 --with build123d --with trimesh --with numpy \
      measure.py --demo --out /tmp/code-cad-smoke
"""

from __future__ import annotations

import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _b123d as helpers  # noqa: E402


DEMO_MODEL = '''from build123d import *

with BuildPart() as bp:
    Box(40, 30, 8)
    fillet(bp.edges().filter_by(Axis.Z), radius=4)
    with Locations((0, 0, 0)):
        Hole(radius=3)

result = bp.part
'''


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--script", help="Path to a build123d model .py file.")
    p.add_argument("--demo", action="store_true",
                   help="Use a built-in demo model instead of --script.")
    p.add_argument("--out", default="./cad-output",
                   help="Output directory (created if missing; used only for "
                        "the demo model file). Default: ./cad-output")
    return p.parse_args(argv)


def _volume(shape):
    """Exact B-rep volume in mm^3 if available, else from the mesh."""
    s = helpers.to_solid_compound(shape)
    v = getattr(s, "volume", None)
    try:
        if callable(v):
            return float(v())
        if v is not None:
            return float(v)
    except Exception:
        pass
    # Mesh fallback.
    try:
        import trimesh
        verts, faces = helpers.tessellate(shape)
        m = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
        return float(abs(m.volume))
    except Exception:
        return None


def _area(shape):
    """Exact B-rep surface area in mm^2 if available, else from the mesh."""
    s = helpers.to_solid_compound(shape)
    a = getattr(s, "area", None)
    try:
        if callable(a):
            return float(a())
        if a is not None:
            return float(a)
    except Exception:
        pass
    try:
        import trimesh
        verts, faces = helpers.tessellate(shape)
        m = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
        return float(m.area)
    except Exception:
        return None


def _center_of_mass(shape):
    """Center of mass (mm). Tries build123d's center(), then mesh centroid."""
    s = helpers.to_solid_compound(shape)
    center_fn = getattr(s, "center", None)
    if callable(center_fn):
        # build123d's center() takes an optional CenterOf enum.
        try:
            import build123d as b3d
            c = center_fn(b3d.CenterOf.MASS)
        except Exception:
            try:
                c = center_fn()
            except Exception:
                c = None
        if c is not None:
            try:
                return [round(c.X, 6), round(c.Y, 6), round(c.Z, 6)]
            except Exception:
                pass
    try:
        import trimesh
        verts, faces = helpers.tessellate(shape)
        m = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
        com = m.center_mass
        return [round(float(com[0]), 6), round(float(com[1]), 6),
                round(float(com[2]), 6)]
    except Exception:
        return None


def main(argv=None) -> int:
    args = parse_args(argv)
    out = helpers.ensure_out(args.out)

    if args.demo:
        script_path = out / "_demo_model.py"
        script_path.write_text(DEMO_MODEL, encoding="utf-8")
        helpers.log(f"[measure] wrote demo model -> {script_path}")
    elif args.script:
        script_path = Path(args.script).expanduser().resolve()
    else:
        helpers.log("ERROR: provide --script <model.py> or --demo")
        return 2

    helpers.log(f"[measure] loading shape from {script_path} ...")
    shape = helpers.load_shape(script_path)
    helpers.log("[measure] computing geometry ...")

    bbox = helpers.bounding_box(shape)
    volume_mm3 = _volume(shape)
    area_mm2 = _area(shape)
    com = _center_of_mass(shape)
    counts = helpers.topology_counts(shape)

    report = {
        "ok": True,
        "script": str(script_path),
        "units": "mm",
        "bounding_box_mm": bbox,
        "dimensions_mm": (bbox["size"] if bbox else None),
        "volume_mm3": (round(volume_mm3, 4) if volume_mm3 is not None else None),
        "volume_cm3": (round(volume_mm3 / 1000.0, 6)
                       if volume_mm3 is not None else None),
        "surface_area_mm2": (round(area_mm2, 4) if area_mm2 is not None else None),
        "center_of_mass_mm": com,
        "counts": counts,
    }
    print(json.dumps(report, indent=2))
    helpers.log("[measure] OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

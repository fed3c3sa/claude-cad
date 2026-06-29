#!/usr/bin/env python3
"""snapshot.py - headless PNG previews of a build123d model.

Renders one PNG per requested view by tessellating the shape to a triangle mesh
and drawing it with matplotlib's 3D Poly3DCollection. This needs NO GPU, NO
display server, and NO OpenSCAD/VTK window - it works on headless CI and inside
sandboxes (matplotlib 'Agg' backend).

Views (camera elev/azim):
  iso   -> elev=30,  azim=-60   (default 3/4 view)
  front -> elev=0,   azim=-90
  back  -> elev=0,   azim=90
  top   -> elev=90,  azim=-90
  bottom-> elev=-90, azim=-90
  right -> elev=0,   azim=0
  left  -> elev=0,   azim=180

Examples
--------
  uv run --python 3.12 --with build123d --with trimesh --with matplotlib \
      --with numpy snapshot.py --script examples/bracket.py --views iso,front,top

  uv run --python 3.12 --with build123d --with trimesh --with matplotlib \
      --with numpy snapshot.py --demo --size 1024x768 --out /tmp/code-cad-smoke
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

# Camera angles (elevation, azimuth) in degrees for each named view.
VIEW_ANGLES = {
    "iso": (30, -60),
    "front": (0, -90),
    "back": (0, 90),
    "top": (90, -90),
    "bottom": (-90, -90),
    "right": (0, 0),
    "left": (0, 180),
}


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--script", help="Path to a build123d model .py file.")
    p.add_argument("--demo", action="store_true",
                   help="Use a built-in demo model instead of --script.")
    p.add_argument("--views", default="iso,front,top,right",
                   help="Comma-separated views from: "
                        f"{','.join(VIEW_ANGLES)}. Default: iso,front,top,right")
    p.add_argument("--size", default="800x600",
                   help="Pixel size WxH per PNG. Default: 800x600")
    p.add_argument("--name", default=None,
                   help="Base filename. Default: the script stem, or 'part'.")
    p.add_argument("--out", default="./cad-output",
                   help="Output directory (created if missing). Default: ./cad-output")
    return p.parse_args(argv)


def _parse_size(s: str):
    try:
        w, h = s.lower().split("x")
        return max(1, int(w)), max(1, int(h))
    except Exception:
        raise SystemExit(f"ERROR: bad --size {s!r}; expected e.g. 800x600")


def _render_view(verts, faces, elev, azim, w_px, h_px, out_path):
    """Draw the mesh from one camera angle into a PNG via matplotlib (Agg)."""
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")  # headless: no display required
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    dpi = 100
    fig = plt.figure(figsize=(w_px / dpi, h_px / dpi), dpi=dpi)
    ax = fig.add_subplot(111, projection="3d")

    # Build the triangle polygons and a simple flat-shaded look.
    tris = verts[faces]
    coll = Poly3DCollection(tris, alpha=1.0, linewidths=0.15)
    coll.set_facecolor((0.65, 0.72, 0.82))   # cool steel-blue
    coll.set_edgecolor((0.25, 0.30, 0.38, 0.45))
    ax.add_collection3d(coll)

    # Fit the view to the geometry and lock equal aspect by cubing the limits.
    mins = verts.min(axis=0)
    maxs = verts.max(axis=0)
    center = (mins + maxs) / 2.0
    span = float((maxs - mins).max()) or 1.0
    half = span * 0.55  # small margin
    ax.set_xlim(center[0] - half, center[0] + half)
    ax.set_ylim(center[1] - half, center[1] + half)
    ax.set_zlim(center[2] - half, center[2] + half)
    try:
        ax.set_box_aspect((1, 1, 1))  # matplotlib >= 3.3
    except Exception:
        pass

    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    fig.tight_layout(pad=0)
    fig.savefig(out_path, dpi=dpi, bbox_inches="tight", pad_inches=0.05,
                facecolor="white")
    plt.close(fig)


def main(argv=None) -> int:
    args = parse_args(argv)
    out = helpers.ensure_out(args.out)
    w_px, h_px = _parse_size(args.size)

    views = [v.strip().lower() for v in args.views.split(",") if v.strip()]
    bad = [v for v in views if v not in VIEW_ANGLES]
    if bad:
        helpers.log(f"ERROR: unknown view(s): {bad}. Valid: {sorted(VIEW_ANGLES)}")
        return 2
    if not views:
        helpers.log("ERROR: no views requested.")
        return 2

    if args.demo:
        script_path = out / "_demo_model.py"
        script_path.write_text(DEMO_MODEL, encoding="utf-8")
        helpers.log(f"[snapshot] wrote demo model -> {script_path}")
        default_name = "part"
    elif args.script:
        script_path = Path(args.script).expanduser().resolve()
        default_name = script_path.stem
    else:
        helpers.log("ERROR: provide --script <model.py> or --demo")
        return 2

    name = args.name or default_name

    helpers.log(f"[snapshot] loading shape from {script_path} ...")
    shape = helpers.load_shape(script_path)
    helpers.log("[snapshot] tessellating ...")
    verts, faces = helpers.tessellate(shape)
    helpers.log(f"[snapshot] mesh: {len(verts)} verts, {len(faces)} faces")

    produced = {}
    for view in views:
        elev, azim = VIEW_ANGLES[view]
        png = out / f"{name}_{view}.png"
        helpers.log(f"[snapshot] rendering {view} (elev={elev}, azim={azim}) "
                    f"-> {png} ...")
        _render_view(verts, faces, elev, azim, w_px, h_px, str(png))
        produced[view] = str(png.resolve())

    summary = {
        "ok": len(produced) == len(views),
        "script": str(script_path),
        "size_px": [w_px, h_px],
        "mesh": {"vertices": int(len(verts)), "faces": int(len(faces))},
        "produced": produced,             # view -> absolute PNG path
    }
    print(json.dumps(summary, indent=2))
    helpers.log(f"[snapshot] OK: wrote {len(produced)} PNG(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

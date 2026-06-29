#!/usr/bin/env python3
"""build.py - "does my build123d model build?" check.

Loads a build123d model script, confirms it yields a valid solid, and prints a
summary: validity flag (if the kernel exposes one), topology counts
(solids/faces/edges/vertices), and the bounding box. Optionally caches the
shape to STEP and/or BREP so downstream tools can reuse it.

Examples
--------
  # Validate a model
  uv run --python 3.12 --with build123d --with trimesh --with numpy \
      build.py --script examples/bracket.py

  # Validate the built-in demo (writes a tiny example model first)
  uv run --python 3.12 --with build123d --with trimesh --with numpy \
      build.py --demo --out /tmp/code-cad-smoke

  # Validate and cache a STEP + BREP copy
  build.py --script model.py --cache step,brep --out ./cad-output
"""

from __future__ import annotations

import sys
import json
import argparse
from pathlib import Path

# Allow running both as `python scripts/build.py` and via an absolute path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _b123d as helpers  # noqa: E402


DEMO_MODEL = '''"""Auto-generated demo model for code-cad build.py --demo."""
from build123d import *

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
    p.add_argument("--script", help="Path to a build123d model .py file "
                                     "(must set `result`, `part`, or `obj`).")
    p.add_argument("--demo", action="store_true",
                   help="Write and validate a built-in demo model instead of "
                        "--script (handy for smoke tests).")
    p.add_argument("--out", default="./cad-output",
                   help="Output directory (created if missing). Default: ./cad-output")
    p.add_argument("--cache", default="",
                   help="Comma-separated cache formats to also write: step, brep. "
                        "Default: none.")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    out = helpers.ensure_out(args.out)

    # Resolve the script path (writing the demo model if requested).
    if args.demo:
        script_path = out / "_demo_model.py"
        script_path.write_text(DEMO_MODEL, encoding="utf-8")
        helpers.log(f"[build] wrote demo model -> {script_path}")
    elif args.script:
        script_path = Path(args.script).expanduser().resolve()
    else:
        helpers.log("ERROR: provide --script <model.py> or --demo")
        return 2

    helpers.log(f"[build] loading shape from {script_path} ...")
    shape = helpers.load_shape(script_path)
    helpers.log("[build] shape loaded; analysing topology ...")

    valid = helpers.is_valid(shape)
    counts = helpers.topology_counts(shape)
    bbox = helpers.bounding_box(shape)

    # A model that built but has zero solids is almost certainly a mistake.
    builds_ok = (counts.get("solids") or 0) > 0 or (counts.get("faces") or 0) > 0

    cached = {}
    cache_formats = [f.strip().lower() for f in args.cache.split(",") if f.strip()]
    if cache_formats:
        import build123d as b3d
        stem = script_path.stem
        if "step" in cache_formats:
            step_path = out / f"{stem}.step"
            try:
                b3d.export_step(helpers.to_solid_compound(shape), str(step_path))
                cached["step"] = str(step_path)
                helpers.log(f"[build] cached STEP -> {step_path}")
            except Exception as exc:
                helpers.log(f"[build] WARNING: STEP cache failed: {exc}")
        if "brep" in cache_formats:
            brep_path = out / f"{stem}.brep"
            try:
                # Solid/Compound expose .export_brep in build123d.
                helpers.to_solid_compound(shape).export_brep(str(brep_path))
                cached["brep"] = str(brep_path)
                helpers.log(f"[build] cached BREP -> {brep_path}")
            except Exception as exc:
                helpers.log(f"[build] WARNING: BREP cache failed: {exc}")

    summary = {
        "ok": bool(builds_ok),
        "script": str(script_path),
        "is_valid": valid,                # None if the kernel didn't expose it
        "counts": counts,                 # solids / faces / edges / vertices
        "bounding_box_mm": bbox,          # min / max / size (mm)
        "cached": cached,                 # any STEP/BREP copies written
    }
    print(json.dumps(summary, indent=2))

    if not builds_ok:
        helpers.log("[build] ERROR: model produced no solids/faces.")
        return 1
    helpers.log("[build] OK: model builds.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""export.py - export a build123d model to STEP / STL / 3MF / GLB.

Loads a build123d model script and writes the shape in one or more formats:

  step  - ISO 10303 B-rep (build123d.export_step)        [exact, CAD interchange]
  stl   - triangle mesh   (build123d.export_stl)          [3D printing]
  3mf   - 3D Manufacturing Format (build123d.export_3mf,  [modern 3D printing]
          else trimesh fallback)
  glb   - binary glTF     (trimesh, from a tessellated mesh) [web / viewers]

Examples
--------
  uv run --python 3.12 --with build123d --with trimesh --with numpy \
      export.py --script examples/bracket.py --format step,stl --out ./cad-output

  uv run --python 3.12 --with build123d --with trimesh --with numpy \
      export.py --demo --format step,stl,3mf,glb --name widget --out /tmp/out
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

VALID_FORMATS = {"step", "stl", "3mf", "glb"}


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--script", help="Path to a build123d model .py file.")
    p.add_argument("--demo", action="store_true",
                   help="Use a built-in demo model instead of --script.")
    p.add_argument("--format", default="step,stl",
                   help="Comma-separated formats: step,stl,3mf,glb. Default: step,stl")
    p.add_argument("--name", default=None,
                   help="Base filename (without extension). "
                        "Default: the script stem, or 'part' for --demo.")
    p.add_argument("--out", default="./cad-output",
                   help="Output directory (created if missing). Default: ./cad-output")
    return p.parse_args(argv)


def _export_step(shape, path: Path):
    import build123d as b3d
    b3d.export_step(helpers.to_solid_compound(shape), str(path))


def _export_stl(shape, path: Path):
    # Reuse the robust exporter from the helper (handles version differences).
    tmp = helpers.export_stl_temp(shape)
    if tmp.resolve() != path.resolve():
        path.write_bytes(tmp.read_bytes())
        try:
            tmp.unlink()
        except OSError:
            pass


def _export_3mf(shape, path: Path):
    import build123d as b3d
    s = helpers.to_solid_compound(shape)
    # Preferred: native build123d 3MF via the Mesher class (lib3mf backend).
    Mesher = getattr(b3d, "Mesher", None)
    if Mesher is not None:
        try:
            m = Mesher()
            m.add_shape(s)
            m.write(str(path))
            if path.is_file() and path.stat().st_size > 0:
                return
        except Exception:
            pass  # fall through to trimesh
    # Fallback: tessellate then write via trimesh (needs networkx for 3mf).
    import trimesh
    verts, faces = helpers.tessellate(shape)
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    mesh.export(str(path), file_type="3mf")


def _export_glb(shape, path: Path):
    import build123d as b3d
    s = helpers.to_solid_compound(shape)
    # Preferred: native build123d binary glTF (no trimesh dependency).
    export_gltf = getattr(b3d, "export_gltf", None)
    if export_gltf is not None:
        try:
            export_gltf(s, str(path), unit=b3d.Unit.MM, binary=True)
            if path.is_file() and path.stat().st_size > 0:
                return
        except Exception:
            pass  # fall through to trimesh
    # Fallback: tessellate then write a GLB scene with trimesh.
    import trimesh
    verts, faces = helpers.tessellate(shape)
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    scene = trimesh.Scene(mesh)
    scene.export(str(path), file_type="glb")


EXPORTERS = {
    "step": (_export_step, ".step"),
    "stl": (_export_stl, ".stl"),
    "3mf": (_export_3mf, ".3mf"),
    "glb": (_export_glb, ".glb"),
}


def main(argv=None) -> int:
    args = parse_args(argv)
    out = helpers.ensure_out(args.out)

    formats = [f.strip().lower() for f in args.format.split(",") if f.strip()]
    bad = [f for f in formats if f not in VALID_FORMATS]
    if bad:
        helpers.log(f"ERROR: unknown format(s): {bad}. "
                    f"Valid: {sorted(VALID_FORMATS)}")
        return 2
    if not formats:
        helpers.log("ERROR: no formats requested (use --format step,stl,...).")
        return 2

    if args.demo:
        script_path = out / "_demo_model.py"
        script_path.write_text(DEMO_MODEL, encoding="utf-8")
        helpers.log(f"[export] wrote demo model -> {script_path}")
        default_name = "part"
    elif args.script:
        script_path = Path(args.script).expanduser().resolve()
        default_name = script_path.stem
    else:
        helpers.log("ERROR: provide --script <model.py> or --demo")
        return 2

    name = args.name or default_name

    helpers.log(f"[export] loading shape from {script_path} ...")
    shape = helpers.load_shape(script_path)

    produced: dict[str, str] = {}
    errors: dict[str, str] = {}
    for fmt in formats:
        fn, ext = EXPORTERS[fmt]
        target = out / f"{name}{ext}"
        helpers.log(f"[export] writing {fmt.upper()} -> {target} ...")
        try:
            fn(shape, target)
            if target.is_file() and target.stat().st_size > 0:
                produced[fmt] = str(target.resolve())
            else:
                errors[fmt] = "exporter produced no/empty file"
        except SystemExit as exc:
            errors[fmt] = str(exc)
        except Exception as exc:
            errors[fmt] = f"{type(exc).__name__}: {exc}"
            helpers.log(f"[export] WARNING: {fmt} failed: {exc}")

    summary = {
        "ok": len(produced) > 0 and not errors,
        "script": str(script_path),
        "produced": produced,                       # fmt -> absolute path
        "errors": errors,                           # fmt -> message (if any)
        "sizes_bytes": {fmt: Path(p).stat().st_size
                        for fmt, p in produced.items()},
    }
    print(json.dumps(summary, indent=2))

    if errors:
        helpers.log(f"[export] completed with errors in: {sorted(errors)}")
        return 1
    helpers.log(f"[export] OK: wrote {len(produced)} file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

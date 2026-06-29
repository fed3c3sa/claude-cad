---
name: code-cad
description: Parametric solid modeling in Python with build123d (OpenCASCADE/OCP kernel). Use when the user wants to design a 3D part from code, build a parametric model, validate that a build123d script produces a valid solid, export to STEP/STL/3MF/GLB, measure a model (bounding box, volume, surface area, center of mass, face/edge counts), or render headless PNG previews of a part. Triggers on build123d, BuildPart/BuildSketch, parametric CAD, solid modeling, brackets, mounting plates, extrude/fillet/chamfer/revolve/loft, holes/counterbores, STEP export, mesh export for 3D printing.
---

Author, validate, measure, export, and preview parametric 3D solids written as build123d Python scripts — entirely headless, no GUI or GPU required.

## When to use
- The user describes a 3D part to design "in code" / parametrically (dimensions as variables).
- You have (or will write) a build123d script and need to confirm it builds into a valid solid.
- You need real CAD output: **STEP** (exact B-rep for CAD/CNC), **STL** / **3MF** (3D printing), **GLB** (web viewers).
- You need geometry facts: bounding box, volume, surface area, center of mass, topology counts.
- You need quick PNG previews of a part from standard view angles, without a display server.

## When NOT to use
- Pure 2D drafting / DXF / SVG → use the `dxf-cad` skill.
- OpenSCAD `.scad` source → use the `openscad-cad` skill.
- Mesh repair / boolean on existing STLs only (no parametric authoring) → a mesh skill is a better fit.
- The user just wants to *view* an existing STEP/STL with no code involved.

## How to use
Write the model as a `.py` file that imports build123d and assigns the finished
part to a top-level variable named **`result`** (falls back to `part`, then
`obj`, then the last shape created). A ready example lives in `examples/bracket.py`.

```python
from build123d import *
with BuildPart() as bp:
    Box(40, 30, 8)
    fillet(bp.edges().filter_by(Axis.Z), radius=4)
    Hole(radius=3)
result = bp.part        # <-- code-cad looks for this
```

build123d ships the OpenCASCADE (OCP) kernel and **only has wheels for Python
3.10–3.12 (NOT 3.13)**, so always pin **Python 3.12**.

### Claude Code / Desktop (plugin installed) — use `uv`
```bash
# Does my model build? (validity + counts + bounding box)
uv run --python 3.12 --with build123d --with trimesh --with numpy \
  "${CLAUDE_PLUGIN_ROOT}/skills/code-cad/scripts/build.py" \
  --script model.py --out ./cad-output

# Export to one or more formats
uv run --python 3.12 --with build123d --with trimesh --with numpy \
  "${CLAUDE_PLUGIN_ROOT}/skills/code-cad/scripts/export.py" \
  --script model.py --format step,stl,3mf,glb --name part --out ./cad-output

# Geometric report (JSON: dims, volume, area, COM, counts)
uv run --python 3.12 --with build123d --with trimesh --with numpy \
  "${CLAUDE_PLUGIN_ROOT}/skills/code-cad/scripts/measure.py" \
  --script model.py --out ./cad-output

# Headless PNG previews (matplotlib Agg — no GPU/display)
uv run --python 3.12 --with build123d --with trimesh --with matplotlib --with numpy \
  "${CLAUDE_PLUGIN_ROOT}/skills/code-cad/scripts/snapshot.py" \
  --script model.py --views iso,front,top,right --size 800x600 --out ./cad-output
```

### Portable / Cowork code-execution sandbox (no uv, skill uploaded as a zip)
```bash
pip install build123d trimesh matplotlib numpy
python scripts/build.py    --script model.py --out ./cad-output
python scripts/export.py   --script model.py --format step,stl,3mf,glb
python scripts/measure.py  --script model.py
python scripts/snapshot.py --script model.py --views iso,front,top,right
```

Every script also accepts **`--demo`** (instead of `--script`) to run a tiny
built-in model — handy for verifying the environment is wired up.

## Outputs
Written to `--out` (default `./cad-output`, created if missing):
- `export.py` → `<name>.step`, `<name>.stl`, `<name>.3mf`, `<name>.glb`
- `build.py` → optional `<stem>.step` / `<stem>.brep` cache via `--cache step,brep`
- `snapshot.py` → `<name>_<view>.png` (one per view: `iso,front,back,top,bottom,right,left`)
- `measure.py` → no files; prints a JSON report

All scripts print a concise **JSON summary to stdout** (absolute output paths +
key facts) and human-readable progress to stderr; they exit nonzero on failure.

## Tips / gotchas
- **Always pin `--python 3.12`.** Python 3.13 has no OCP wheel and the run will fail.
- First run downloads ~60 MB of `cadquery-ocp` plus deps (one-time); subsequent
  runs are fast because `uv` caches the environment.
- Units are **millimetres** throughout (build123d's default). Volume is reported
  in both mm³ and cm³.
- STEP/3MF/GLB use native build123d exporters (`export_step`, `Mesher`,
  `export_gltf`); STL and the snapshot mesh go through a robust STL round-trip.
- `snapshot.py` renders a flat-shaded triangle mesh with matplotlib — great for
  quick previews and diffs, not photorealistic. For a true render, export GLB
  and open it in a viewer.
- If "no build123d shape was found" appears, make sure your script sets
  `result = ...` (or `part`/`obj`) at module level.

See **reference.md** for a practical build123d cheat-sheet (contexts, ops,
locations/workplanes, holes, and exporters).

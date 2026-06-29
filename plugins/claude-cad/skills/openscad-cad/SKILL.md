---
name: openscad-cad
description: Script-based CAD via the OpenSCAD CLI. Use when the user has (or wants to author) a .scad model and needs to compile-check/validate it, render PNG previews from iso/front/top/right views, or export to 3D (STL, 3MF, OFF, CSG) and 2D (DXF, SVG via projection()) formats. Triggers on "OpenSCAD", ".scad", "render scad", "export scad to STL/DXF/SVG", "validate scad", parametric script CAD.
---

Wraps the OpenSCAD command-line interface for validating, previewing, and exporting `.scad` models.

## When to use
- The user has a `.scad` file (or wants one authored) and needs to **validate** it compiles cleanly.
- The user wants **PNG previews** from standard camera angles (iso, front, top, right, ...).
- The user wants to **export** a model to STL/3MF/OFF/CSG (3D) or DXF/SVG (2D, from `projection()` or 2D primitives).

## When NOT to use
- For programmatic, Python-driven solid modeling (BREP, fillets, STEP/GLB export) prefer the `build123d` skill.
- For pure mesh repair/conversion of existing STL/OBJ files with no `.scad` source.

## Requirements
- The **`openscad` binary** must be installed (no pip dependencies).
  - macOS: `brew install --cask openscad`
  - Debian/Ubuntu: `sudo apt install openscad`
  - Other: download from https://openscad.org/downloads.html
  - Custom path: set the `OPENSCAD` env var to the binary.
- If the binary is missing, every script prints clear install-guidance JSON and exits nonzero (no crash).

## How to use

Each script takes `--out <dir>` (default `./cad-output`) and prints a JSON summary to stdout.

**Claude Code / Desktop (plugin installed):**
```bash
# Validate (compile-check with --hardwarnings)
uv run --python 3.12 "${CLAUDE_PLUGIN_ROOT}/skills/openscad-cad/scripts/validate.py" \
  --file "${CLAUDE_PLUGIN_ROOT}/skills/openscad-cad/examples/box.scad"

# Render previews (one PNG per view)
uv run --python 3.12 "${CLAUDE_PLUGIN_ROOT}/skills/openscad-cad/scripts/render.py" \
  --file model.scad --views iso,front,top,right --size 1024x768 --out ./cad-output

# Export 3D and/or 2D formats
uv run --python 3.12 "${CLAUDE_PLUGIN_ROOT}/skills/openscad-cad/scripts/export.py" \
  --file model.scad --format stl,3mf,off --out ./cad-output
uv run --python 3.12 "${CLAUDE_PLUGIN_ROOT}/skills/openscad-cad/scripts/export.py" \
  --file plate2d.scad --format dxf,svg --out ./cad-output
```

**Portable / Cowork code-execution sandbox (no uv, files uploaded as a skill zip):**
```bash
# No pip deps needed — just the openscad binary on PATH.
python scripts/validate.py --file examples/box.scad
python scripts/render.py   --file examples/box.scad --views iso,front --size 800x600
python scripts/export.py   --file examples/box.scad --format stl
python scripts/export.py   --file examples/plate2d.scad --format dxf,svg
```

### Script reference
- `validate.py --file <model.scad> [--out DIR]` — compiles to a temp CSG with `--hardwarnings`; reports `ok`, warnings, errors.
- `render.py --file <model.scad> [--views iso,front,top,right] [--size WxH] [--colorscheme NAME] [--out DIR]` — one PNG per view. Views: `iso, front, back, top, bottom, left, right`.
- `export.py --file <model.scad> --format <list> [--out DIR]` — formats: `stl, 3mf, off, csg` (3D) and `dxf, svg` (2D; model geometry must be 2D).

## Outputs
- `validate.py`: JSON only (no persisted artifact; temp CSG is removed).
- `render.py`: `<model>_<view>.png` in `--out`.
- `export.py`: `<model>.<fmt>` in `--out`.
- All produced paths are reported as absolute paths in the stdout JSON.

## Tips / gotchas
- **2D exports (DXF/SVG)** require the top-level geometry to be 2D — use `projection()` to flatten a 3D solid, or 2D primitives directly. Exporting a 3D solid to DXF/SVG will fail. See `examples/plate2d.scad`.
- Increase smoothness with `$fn` (or `$fa`/`$fs`) inside the model; higher values mean slower renders and larger meshes.
- Override model parameters at the CLI by editing the `.scad`, or pass `-D 'name=value'` through a future flag; the example `box.scad` exposes `width/depth/height/wall/...`.
- `render.py` uses `--viewall --autocenter` so the model is framed regardless of its absolute coordinates; the chosen view only sets the rotation.
- Exit codes: `0` success, `1` validation/render/export failure, `2` bad args/missing file, `3` openscad binary not installed.

See `reference.md` for OpenSCAD language essentials (modules, `$fn/$fa/$fs`, transforms, booleans, extrudes, `projection()`) and the CLI flags used.

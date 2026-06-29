---
name: mesh-3dprint
description: Mesh repair, printability analysis, and slice previews for 3D printing using trimesh (pure Python, no system binaries). Use when the user wants to check if a mesh is printable, find/fix holes, make a mesh watertight, repair normals or non-manifold geometry, measure volume/wall thickness/bounding box, convert between STL/3MF/OBJ/PLY/GLB, or preview horizontal cross-sections/layers of an STL/3MF/OBJ/PLY/GLB model.
---

Analyze, repair, and preview 3D-print meshes with trimesh. Runs anywhere — pure Python, no OpenSCAD/CGAL binaries required. All measurements assume millimetres (the 3D-printing convention).

## When to use
- "Is this STL printable / watertight / manifold?" -> `analyze.py`
- "Fix the holes / normals / make it watertight" or "convert OBJ to STL/3MF" -> `repair.py`
- "Show me the cross-section / layers / footprint of this model" -> `slice_preview.py`
- Computing volume, surface area, bounding box, component count, or an approximate minimum wall thickness.
- Handles STL, 3MF, OBJ, PLY, GLB/GLTF (scenes are concatenated into one mesh).

## When NOT to use
- Authoring/parametric CAD from scratch -> use the `build123d` or `openscad` skills.
- Actual G-code slicing for a printer (this only previews cross-sections; it is not a slicer like Cura/PrusaSlicer).
- 2D DXF work -> use the `dxf-cad` skill.

## How to use

Two invocation forms — both run the same scripts.

**Claude Code / Desktop (plugin installed, uv available):**

```bash
# Printability report
uv run --python 3.12 --with "trimesh[easy]" --with matplotlib \
  "${CLAUDE_PLUGIN_ROOT}/skills/mesh-3dprint/scripts/analyze.py" --file model.stl --out ./cad-output

# Repair + export (default STL; add more with --format stl,3mf,obj,glb,ply)
uv run --python 3.12 --with "trimesh[easy]" --with manifold3d \
  "${CLAUDE_PLUGIN_ROOT}/skills/mesh-3dprint/scripts/repair.py" --file model.stl --format stl,3mf --out ./cad-output

# Cross-section preview (one height or N evenly spaced layers)
uv run --python 3.12 --with "trimesh[easy]" --with matplotlib \
  "${CLAUDE_PLUGIN_ROOT}/skills/mesh-3dprint/scripts/slice_preview.py" --file model.stl --layers 5 --out ./cad-output
```

**Portable / Cowork code-execution sandbox (no uv; files uploaded as a skill zip):**

```bash
pip install "trimesh[easy]" matplotlib manifold3d
python scripts/analyze.py       --file model.stl --out ./cad-output
python scripts/repair.py        --file model.stl --format stl,3mf --out ./cad-output
python scripts/slice_preview.py --file model.stl --layers 5 --out ./cad-output
```

Every script also accepts `--demo` (uses a built-in trimesh primitive) so you can verify it works with no input file. `--out` defaults to `./cad-output` and is created if missing.

## Outputs
All outputs land in `--out` (default `./cad-output`); every script also prints a JSON summary to stdout with absolute paths.
- `analyze.py` -> `analysis_report.json` (watertight, winding, volume mm^3/cm^3, area, bbox, component count, faces/vertices, Euler number, estimated min wall thickness, severity-tagged issues + fixes).
- `repair.py` -> `<name>_repaired.<fmt>` for each requested format, plus before/after stats and whether it became watertight.
- `slice_preview.py` -> one `.svg` and one `.png` per non-empty section, plus per-layer area/perimeter.

## Tips / gotchas
- Volume is only trustworthy when the mesh is **watertight**; for open meshes `analyze.py` reports volume as `null`. Repair first.
- Minimum wall thickness is an **estimate** (inward ray sampling) — label it as such; verify in your slicer for tolerance-critical parts.
- Install `manifold3d` to enable robust boolean ops (used by the `--demo` mesh and any boolean-based repair). Without it the demo falls back to a plain box.
- Units are assumed mm. If your file is in metres/inches, scale before trusting absolute numbers.
- GLB/OBJ scenes with multiple objects are concatenated into a single mesh on load.

See `reference.md` for trimesh essentials (formats, watertight vs. manifold, repair ops, sectioning) and a printability checklist.

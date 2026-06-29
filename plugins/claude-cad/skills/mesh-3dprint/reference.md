# trimesh essentials for 3D printing

Quick reference for the mesh-3dprint skill. Units are assumed to be
**millimetres** throughout (the de-facto 3D-printing convention).

## Loading & exporting

```python
import trimesh

# force="mesh" coerces a multi-object Scene into a single Trimesh-like result.
m = trimesh.load("part.glb", force="mesh", process=False)

# Scenes can also be flattened explicitly:
if isinstance(m, trimesh.Scene):
    m = trimesh.util.concatenate(m.dump())

m.export("part.stl")   # extension picks the writer
m.export("part.3mf")   # 3MF, OBJ, PLY, GLB all supported
```

- `process=False` keeps the geometry as-authored so analysis reflects the real
  file; repair then applies changes deliberately.
- The skill's `_mesh.load_mesh()` wraps all of this and always returns one
  `Trimesh` (concatenating scenes/lists), failing loudly if empty.

### Formats at a glance
| Format | Read | Write | Notes |
|--------|------|-------|-------|
| STL    | yes  | yes   | Most common print format; no units, no color. |
| 3MF    | yes  | yes   | Modern print format; carries units/metadata. |
| OBJ    | yes  | yes   | May be a multi-object scene. |
| PLY    | yes  | yes   | Good for vertex colors / scan data. |
| GLB/GLTF | yes | yes  | Scene graph; concatenate to one mesh for printing. |

## Watertight vs. manifold

- **Watertight** (`mesh.is_watertight`): the surface is fully closed — every
  edge is shared by exactly two faces, so the mesh bounds a solid volume. This
  is the single most important property for printing; slicers need a closed
  solid to compute shells and infill.
- **Winding consistent** (`mesh.is_winding_consistent`): adjacent faces wind
  the same way, so normals point consistently (all outward). Inconsistent
  winding => inside-out shells.
- **Manifold**: every edge is shared by at most two faces and the surface has
  no self-intersections or T-junctions. A watertight + winding-consistent mesh
  is effectively manifold for printing purposes. Non-manifold edges (3+ faces
  on an edge) confuse slicers.
- **`mesh.is_volume`**: trimesh's combined check that the mesh is watertight,
  winding-consistent, and has correct normals — i.e. a valid printable solid.
- **`mesh.euler_number`**: `V - E + F`. For one closed genus-0 solid it is `2`.
  Other values hint at holes (genus > 0) or non-manifold features.

## Repair operations

```python
mesh.merge_vertices()                       # weld coincident vertices
mesh.update_faces(mesh.nondegenerate_faces())  # drop zero-area faces
mesh.update_faces(mesh.unique_faces())      # drop duplicate faces
mesh.remove_unreferenced_vertices()

import trimesh.repair as R
R.fix_winding(mesh)     # make adjacent faces wind consistently
R.fix_inversion(mesh)   # flip if the whole mesh is inside-out
R.fix_normals(mesh)     # recompute consistent outward normals
filled = R.fill_holes(mesh)   # True if mesh became watertight
```

Order matters: weld vertices first (closes cracks), clean faces, then fix
normals, then fill holes, then a final `fix_normals`. The skill's `repair.py`
does exactly this and reports before/after stats.

For boolean-based cleanup or constructing test solids, install **`manifold3d`**
so `mesh.difference()/union()/intersection()` use a robust backend.

## Sections / slicing (cross-sections, not G-code)

```python
section = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])  # Path3D or None
planar, to_3D = section.to_planar()   # Path2D in the cutting plane
area = planar.area        # enclosed area (mm^2)
perimeter = planar.length # outline length (mm)

# Export the outline:
from trimesh.path.exchange.svg_io import export_svg
open("layer.svg", "w").write(export_svg(planar))
```

- `mesh.section_multiplane(...)` can take many parallel slices at once.
- A section returns `None` when the plane misses the mesh.
- This is for *previewing* layers/orientation. It is not a print slicer — use
  Cura / PrusaSlicer / Orca for real G-code.

## Units

trimesh is unit-agnostic; numbers are in the file's own units. This skill
assumes **mm**. If a file is in metres or inches, scale before trusting
absolute volume/area/thickness:

```python
mesh.apply_scale(1000.0)  # metres -> mm
mesh.apply_scale(25.4)    # inches -> mm
```

## Printability checklist

1. **Watertight** — closed solid (`is_watertight` / `is_volume`). Repair holes.
2. **Consistent normals** — all faces wind the same way, pointing outward.
3. **Manifold** — no non-manifold edges (3+ faces per edge), no self-intersections.
4. **Minimum wall thickness** — thin walls (< ~0.8 mm for a 0.4 mm FDM nozzle /
   2 perimeters) may not print. The skill gives an *estimate*; confirm in your
   slicer.
5. **Single intended body** — check `n_connected_components`; stray inner shells
   or debris usually indicate modelling errors.
6. **Sensible orientation & size** — review the bounding box and a slice preview;
   reorient to reduce overhangs/supports and confirm it fits the build plate.
7. **Correct units** — confirm the model is actually in mm.

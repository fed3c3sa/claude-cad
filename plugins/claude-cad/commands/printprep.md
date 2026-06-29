---
description: Analyze and prepare a mesh for 3D printing — repair, printability report, orientation/support advice, clean STL/3MF.
argument-hint: "<path to .stl/.3mf/.obj/.glb> [target: FDM | SLA]"
disable-model-invocation: true
---

Prepare this model for 3D printing: **$ARGUMENTS**

Use the **`mesh-3dprint`** skill and, for the full treatment, the **`print-prep`** agent.

Steps:
1. **Analyze** (`analyze.py`): report watertight/manifold status, volume, bounding box, component count, and the wall-thickness estimate.
2. **Repair** (`repair.py`) if needed; re-analyze to confirm the mesh is watertight and single-bodied. Report before/after.
3. **Orientation & supports:** recommend a print orientation that minimizes supports and maximizes strength; flag overhangs (>45°) and thin walls (note the nozzle assumption). Use `slice_preview.py` to sanity-check layers/islands.
4. **Export** a clean STL (and 3MF if useful); report the path and a slicer-ready summary (orientation, supports, suggested layer height/infill).

Assume millimetres unless told otherwise, and confirm the final mesh is watertight before declaring it print-ready.

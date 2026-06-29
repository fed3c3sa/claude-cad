---
description: Generate or inspect a DXF file (laser/CNC/AutoCAD interchange) headlessly — no AutoCAD required.
argument-hint: "<'create …' or 'inspect <path>.dxf'>"
disable-model-invocation: true
---

Handle this DXF request: **$ARGUMENTS**

Use the **`dxf-cad`** skill (ezdxf — fully headless).

- **Creating:** translate the request into a spec (layers per cutting/engraving operation, mm units, closed polylines for cut paths), run `dxf_write.py`, then run `dxf_read.py` to render a preview PNG and confirm the geometry/extents. Report paths and entity counts.
- **Inspecting:** run `dxf_read.py` on the given file; report units, layers, entity counts by type, bounding-box extents, and a preview PNG. Flag anything that would trip a laser/CNC job (open contours, wrong units, stray layers).

For dimensioned drawing sheets (title block, annotations) prefer `/claude-cad:draft2d`; DXF is for machine-ready geometry interchange.

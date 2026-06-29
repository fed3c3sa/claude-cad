---
description: Create a dimensioned 2D technical drawing (frame, title block, layers) and export SVG/PNG/PDF.
argument-hint: "<drawing description> [e.g. 'A4 drawing of a 100x60 bracket with 4 holes and overall dimensions']"
disable-model-invocation: true
---

Produce a 2D technical drawing for: **$ARGUMENTS**

Use the **`svg-2d-drafting`** skill.

Steps:
1. Decide sheet size (A4/A3) and scale; define the title-block fields (title, author, date, scale, sheet/drawing no.).
2. Lay out the geometry on appropriate **layers** (outline, holes, centrelines, dimensions, annotation) in millimetres.
3. Add proper **dimensions** (linear/aligned/radial/angular) with extension lines, arrowheads and text via the skill's `dimension` helper.
4. Build the drawing spec and run `draft.py` to emit the **SVG** (add `--png`/`--pdf` if requested).
5. Report the output paths and summarize the drawing (sheet, scale, key dimensions).

If the user instead needs a CAD-interchange file for laser/CNC, suggest `/claude-cad:dxf`.

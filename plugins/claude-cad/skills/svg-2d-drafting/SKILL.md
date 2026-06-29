---
name: svg-2d-drafting
description: Produces precision 2D engineering drawings as clean technical SVG (and optional PNG/PDF) from a JSON spec — a framed sheet (A4/A3/custom) with a title block, drafting layers (visible/hidden/centre/dimension), geometric entities, and proper engineering dimensions (linear, aligned, radial, diameter, angular) with extension lines, arrowheads and dimension text, all in millimetres. Use when the user wants a dimensioned technical/mechanical drawing, a drafting sheet with a title block, a part drawing with hole callouts and dimensions, an SVG drafting layout, or asks to annotate a 2D shape with engineering dimensions — NOT for artistic/illustrative SVG.
---

Precision 2D engineering drafting in pure Python: dimensioned technical drawings with a sheet frame, title block, and drafting layers, emitted as SVG (optionally rasterised to PNG/PDF).

## When to use
- The user wants a **dimensioned technical drawing** (mechanical part, plate, bracket, flange, gasket) with measurements.
- They want a proper **drafting sheet**: A4/A3/custom size, inner frame, and a **title block** (title, author, date, scale, sheet, drawing-no, plus extra fields).
- They want **engineering dimensions** drawn correctly: linear (horizontal/vertical), aligned, radial, diameter, angular — with extension lines, arrowheads and dimension text.
- They want output organised on **drafting layers** (visible / hidden / centre / dimension / construction) with correct line weights and dash patterns.
- They have a 2D shape (in mm) and want it annotated, framed, and exported.

## When NOT to use
- Artistic / decorative / general-purpose SVG illustration (this is engineering drafting, not graphic design).
- 3D modelling or solids → use the `build123d` or `openscad` skills.
- Exchange formats for CAM/CAD interop like DXF/STEP → use the `dxf-cad` skill.

## How to use
Two scripts. `draft.py` renders a whole drawing from a JSON spec; `dimension.py` is the dimension engine (importable, also a standalone CLI/demo).

**Claude Code / Desktop (plugin installed):**
```bash
# Sample mechanical part (mounting plate) -> SVG (+ PNG/PDF if cairosvg is present)
uv run --python 3.12 --with svgwrite --with cairosvg \
  "${CLAUDE_PLUGIN_ROOT}/skills/svg-2d-drafting/scripts/draft.py" \
  --demo --out ./cad-output --png

# Render the bundled example spec (plate with holes + dimensions + title block)
uv run --python 3.12 --with svgwrite --with cairosvg \
  "${CLAUDE_PLUGIN_ROOT}/skills/svg-2d-drafting/scripts/draft.py" \
  --spec "${CLAUDE_PLUGIN_ROOT}/skills/svg-2d-drafting/examples/bracket-drawing.json" \
  --out ./cad-output --pdf

# See every dimension kind on a simple shape
uv run --python 3.12 --with svgwrite \
  "${CLAUDE_PLUGIN_ROOT}/skills/svg-2d-drafting/scripts/dimension.py" \
  --demo --out ./cad-output
```

**Portable / Cowork code-execution sandbox (no uv; skill uploaded as a zip):**
```bash
pip install svgwrite           # cairosvg is optional, only for --png / --pdf
python scripts/draft.py --demo --out ./cad-output
python scripts/draft.py --spec examples/bracket-drawing.json --out ./cad-output --png
python scripts/dimension.py --demo --out ./cad-output
```

To draw your own part, author a `spec.json` (see **reference.md** for the full schema) and pass it to `--spec`. Coordinates are in **millimetres** with a Cartesian, bottom-left origin (Y up), just like a drawing board.

`draft.py` flags: `--spec FILE | --demo`, `--out DIR` (default `./cad-output`), `--name BASE`, `--png`, `--pdf`, `--dpi N`.

## Outputs
- `<name>.svg` — the technical drawing in mm (real-size `mm` width/height + a 1:1 `viewBox`), framed, with a title block and layered geometry. This is the primary deliverable.
- `<name>.png` — raster preview at `--dpi` (default 150), only with `--png` **and** `cairosvg` installed.
- `<name>.pdf` — print-ready vector PDF, only with `--pdf` **and** `cairosvg` installed.
- All written to `--out` (created if missing). Each script prints a JSON summary with **absolute** output paths + sheet facts to stdout; progress goes to stderr.

## Tips / gotchas
- **cairosvg is optional.** Without it the SVG is still produced; `--png`/`--pdf` are skipped and a clear install note is printed in the JSON `notes`. On macOS, cairosvg also needs the system cairo lib (`brew install cairo`).
- **Diameter symbol:** the scripts use `Ø` (U+00D8), which renders in essentially every font; the "true" diameter sign U+2300 is avoided because most fonts lack it.
- **Coordinates are mm, Y is up.** Put geometry inside the frame (between `margin` and the title block) and clear of the bottom-right title block.
- **Dimension offsets** are signed perpendicular distances; use negative offsets to place a dimension below/left of the feature. Pick offsets so dimension lines don't collide.
- **Layers carry the line conventions** (weight + dash). Override per-spec via the `layers[]` array; per-entity overrides are also accepted (`stroke`, `strokeWidth`, `fill`, `dash`).
- `dimension.py` is importable: `from dimension import apply_dimension, linear, diameter, ...` to annotate a `Sheet` you build yourself.

See **reference.md** for the complete spec.json schema (sheet / titleBlock / layers[] / entities[] / dimensions[]), a full worked example, and drafting conventions (line weights & types per layer, arrow style, text height vs scale).

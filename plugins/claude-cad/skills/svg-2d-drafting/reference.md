# svg-2d-drafting — reference

Full schema for the `draft.py` JSON spec, plus drafting conventions. All
lengths and coordinates are in **millimetres**. The coordinate system is
**Cartesian with the origin at the bottom-left of the sheet and Y pointing
up** (like a drawing board). `draft.py` flips this into SVG's top-left/Y-down
space for you, so you always author in normal mm coordinates.

---

## 1. Spec top-level shape

```jsonc
{
  "sheet":      { ... },   // sheet size, margin, frame  (optional, defaults to A4)
  "titleBlock": { ... },   // title-block fields         (optional)
  "layers":     [ ... ],   // layer style overrides      (optional)
  "entities":   [ ... ],   // geometry                   (optional)
  "dimensions": [ ... ]    // dimensions                 (optional)
}
```

### 1.1 `sheet`
| key      | type                          | default | meaning |
|----------|-------------------------------|---------|---------|
| `size`   | `"A0".."A5"` or `[w_mm,h_mm]` | `"A4"`  | Paper size. ISO sizes are **landscape** (A4 = 297×210). Custom = explicit `[width, height]` in mm. |
| `margin` | number (mm)                   | `10`    | Inset of the inner drawing frame from the paper edge. |
| `border` | boolean                       | `true`  | Draw the inner frame rectangle. |

Built-in sizes (mm, landscape): A0 1189×841, A1 841×594, A2 594×420,
A3 420×297, A4 297×210, A5 210×148.

### 1.2 `titleBlock`
Rendered in the bottom-right corner of the frame.

| key         | type   | meaning |
|-------------|--------|---------|
| `title`     | string | Drawing title (largest field). |
| `author`    | string | "DRAWN" field. |
| `date`      | string | "DATE" field. |
| `scale`     | string | e.g. `"1:1"`, `"1:2"`, `"2:1"`. |
| `sheet`     | string | e.g. `"1/1"`. |
| `drawingNo` | string | Drawing number (also used as the default output filename). |
| `company`   | string | Optional company row. |
| `width`     | number | Title-block width in mm (default 180). |
| `extra`     | object | Extra `LABEL: value` rows, two cells per row (e.g. material, finish, tolerance). |

### 1.3 `layers[]`
Override or add layer styles. Unspecified layers fall back to the built-in
defaults (§3). Each entry:

| key          | type        | default     | meaning |
|--------------|-------------|-------------|---------|
| `name`       | string      | —           | Layer id referenced by entities/dimensions. |
| `color`      | CSS colour  | `#000000`   | Stroke colour. |
| `weight`     | number (mm) | `0.35`      | Stroke width in mm (true line weight). |
| `dash`       | string/null | `null`      | SVG dasharray in mm, e.g. `"3,2"` (hidden) or `"8,2,1.5,2"` (centre). |
| `description`| string      | `""`        | Free text. |

### 1.4 `entities[]`
Every entity has a `type` and an optional `layer` (default `"visible"`), plus
optional per-entity style overrides: `stroke`, `strokeWidth`, `fill`, `dash`.

| type         | required keys                              | notes |
|--------------|--------------------------------------------|-------|
| `line`       | `p1:[x,y]`, `p2:[x,y]`                      | straight segment |
| `rect`       | `x`, `y`, `w`, `h`                          | lower-left corner at (x,y); optional `rx` for rounded corners |
| `circle`     | `center:[x,y]`, `r`                         | |
| `arc`        | `center:[x,y]`, `r`, `start`, `end`         | angles in degrees, CCW, 0°=+X |
| `polyline`   | `points:[[x,y],...]`                        | open; set `"close": true` to close |
| `polygon`    | `points:[[x,y],...]`                        | closed |
| `text`       | `text`, `at:[x,y]`                          | optional `height` (mm, default 3.5), `anchor` (`start`/`middle`/`end`), `rotate` (deg) |
| `centermark` | `center:[x,y]`                              | convenience centre cross; optional `size` (mm, default 5); defaults to the `center` layer |

### 1.5 `dimensions[]`
Each dimension has a `type` and optional `layer` (default `"dimension"`),
`textHeight` (mm), `text` (override the auto-measured label), and `decimals`
(rounding of the auto label, default 1).

| type       | required keys                          | optional keys |
|------------|----------------------------------------|---------------|
| `linear`   | `p1`, `p2`                             | `offset` (signed mm, perpendicular distance to the dim line), `orientation` (`horizontal`/`vertical`/`auto`) |
| `aligned`  | `p1`, `p2`                             | `offset` |
| `diameter` | `center`, `r`                          | `angle` (deg of the diameter line) |
| `radial`   | `center`, `r`                          | `angle` (deg of the leader) |
| `angular`  | `vertex`, `p1`, `p2`                   | `radius` (mm of the dimension arc) |

Auto labels: `linear`/`aligned` print the measured distance; `diameter`
prints `Ø<value>`; `radial` prints `R<value>`; `angular` prints `<value>°`.
Provide `"text"` to override (e.g. `"text": "Ø10 (x4)"`).

---

## 2. Full worked example

A 297×210 A4 sheet, a 110×70 plate with two top holes and a central bore, a
hidden tab, dimensions, and a title block. (This is the bundled
`examples/bracket-drawing.json`.)

```json
{
  "sheet": { "size": "A4", "margin": 10, "border": true },
  "titleBlock": {
    "title": "L-BRACKET PLATE",
    "author": "F. Cesarini",
    "date": "2026-06-29",
    "scale": "1:1",
    "sheet": "1/1",
    "drawingNo": "CC-BRK-001",
    "company": "claude-cad",
    "width": 175,
    "extra": { "material": "Steel S235", "thickness": "3 mm" }
  },
  "layers": [
    { "name": "visible",   "color": "#101010", "weight": 0.5 },
    { "name": "hidden",    "color": "#404040", "weight": 0.3, "dash": "3,2" },
    { "name": "center",    "color": "#a02020", "weight": 0.25, "dash": "8,2,1.5,2" },
    { "name": "dimension", "color": "#0050b0", "weight": 0.25 }
  ],
  "entities": [
    { "type": "rect", "x": 45, "y": 60, "w": 110, "h": 70, "layer": "visible" },
    { "type": "circle", "center": [62, 113], "r": 5, "layer": "visible" },
    { "type": "centermark", "center": [62, 113], "size": 8 },
    { "type": "circle", "center": [138, 113], "r": 5, "layer": "visible" },
    { "type": "centermark", "center": [138, 113], "size": 8 },
    { "type": "circle", "center": [100, 80], "r": 14, "layer": "visible" },
    { "type": "centermark", "center": [100, 80], "size": 18 },
    { "type": "polyline", "points": [[45,130],[45,145],[155,145],[155,130]], "layer": "hidden" },
    { "type": "text", "text": "ALL HOLES Ø11 UNLESS NOTED", "at": [45, 45], "height": 3.0, "layer": "text" }
  ],
  "dimensions": [
    { "type": "linear", "p1": [45, 60],  "p2": [155, 60],  "offset": -12 },
    { "type": "linear", "p1": [45, 60],  "p2": [45, 130],  "offset": -12 },
    { "type": "linear", "p1": [62, 113], "p2": [138, 113], "offset": 24 },
    { "type": "diameter", "center": [100, 80], "r": 14, "angle": 230 },
    { "type": "diameter", "center": [62, 113], "r": 5, "angle": 135, "text": "Ø10 (x2)" }
  ]
}
```

Render it:
```bash
python scripts/draft.py --spec examples/bracket-drawing.json --out ./cad-output --png
```

---

## 3. Drafting conventions (defaults)

The default layers follow ISO 128-style line types. Tune weights to the plot
scale (the values below suit roughly 1:1–1:5 on A4/A3).

| layer          | line type            | colour    | weight (mm) | use |
|----------------|----------------------|-----------|-------------|-----|
| `visible`      | continuous **thick** | `#101010` | 0.50        | visible part edges & outlines |
| `hidden`       | dashed, thin         | `#404040` | 0.30        | hidden edges (`dash "3,2"`) |
| `center`       | chain (long-short)   | `#a02020` | 0.25        | centre lines / axes (`dash "8,2,1.5,2"`) |
| `dimension`    | continuous, thin     | `#0050b0` | 0.25        | dimension lines, extension lines, leaders |
| `construction` | dotted, very thin    | `#909090` | 0.18        | construction / hatch / phantom (`dash "1,1"`) |
| `border`       | continuous, thick    | `#000000` | 0.70        | sheet frame & title block |
| `text`         | —                    | `#101010` | 0.25        | notes & annotations |

**Line-weight ratio.** A common convention is a 2:1 thick:thin ratio
(here 0.5 mm visible vs 0.25 mm thin). Keep thin lines ≥ ~0.18 mm so they
survive printing.

**Extension & dimension lines.** Extension lines start with a small gap
(~1.5 mm) from the feature and extend ~2 mm past the dimension line; the
dimension line is offset from the part and terminated with filled arrowheads.

**Arrow style.** Solid filled triangular arrowheads, ~2.8 mm long × ~1.0 mm
wide (a roughly 3:1 length:width ratio), tips touching the extension lines.

**Text height vs scale.** Choose dimension text height in mm so it reads at
the *plotted* size. Rules of thumb at 1:1: 2.5–3.5 mm for dimensions and
notes, 5 mm for the drawing title. If you draw at a model scale of `S` (e.g.
2:1 ⇒ S=2) and want a plotted text height `h_plot`, set `textHeight =
h_plot / S` so it prints correctly. Keep all dimension text on one consistent
height per sheet.

**Placement.** Keep the longest/overall dimensions outside the smaller
detail dimensions, avoid crossing dimension lines, and keep all geometry and
dimensions clear of the bottom-right title block.

---

## 4. Using the toolkit from Python

`dimension.py` and `_draw.py` are importable for fully programmatic drawings:

```python
import sys, os
sys.path.insert(0, "scripts")
from _draw import Sheet, TitleBlock
from dimension import linear, diameter, radial, angular, aligned, apply_dimension

sheet = Sheet("A3", margin_mm=10)
sheet.draw_border()
sheet.draw_title_block(TitleBlock(title="MY PART", scale="1:1", drawing_no="X-1"))

sheet.rect(40, 40, 120, 60, layer="visible")        # mm, lower-left origin
sheet.circle((100, 70), 18, layer="visible")
linear(sheet, (40, 40), (160, 40), offset=-12)       # overall width
diameter(sheet, (100, 70), 18, angle_deg=135)        # Ø36

sheet.save("part.svg")
```

`apply_dimension(sheet, {...})` takes a single dimension dict (same schema as
§1.5) and is what `draft.py` calls for each item in `dimensions[]`.

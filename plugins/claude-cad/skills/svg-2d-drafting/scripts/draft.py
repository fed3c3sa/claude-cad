#!/usr/bin/env python3
"""draft.py -- build a precision 2D engineering drawing from a JSON spec.

Reads a JSON spec describing the sheet (A4 / A3 / custom), the title-block
fields, the drawing layers and the geometric entities + dimensions, and emits
a clean technical SVG (mm units, framed, with a title block). Optionally
rasterises to PNG and/or PDF via ``cairosvg`` if it is installed.

A ``--demo`` mode builds a sample mechanical-part drawing (a mounting plate
with holes) so you can see the output without writing a spec first.

See ``reference.md`` for the full spec schema.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Sequence

# Make sibling helpers importable whether run as a file or imported.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _draw import Sheet, LayerStyle, TitleBlock  # noqa: E402
import dimension as dim_lib  # noqa: E402


# --------------------------------------------------------------------------
# Entity rendering -- maps spec entity dicts onto Sheet primitives.
# --------------------------------------------------------------------------
def _render_entity(sheet: Sheet, ent: dict[str, Any]) -> None:
    kind = ent.get("type")
    layer = ent.get("layer", "visible")
    # pull through any explicit style overrides
    over = {}
    for k in ("stroke", "stroke_width", "fill", "dash"):
        camel = {"stroke_width": "strokeWidth"}.get(k, k)
        if camel in ent:
            over[k] = ent[camel]

    if kind == "line":
        sheet.line(ent["p1"], ent["p2"], layer=layer, **over)
    elif kind == "rect":
        sheet.rect(float(ent["x"]), float(ent["y"]), float(ent["w"]), float(ent["h"]),
                   layer=layer, rx=float(ent.get("rx", 0.0)), **over)
    elif kind == "circle":
        sheet.circle(ent["center"], float(ent["r"]), layer=layer, **over)
    elif kind == "arc":
        sheet.arc(ent["center"], float(ent["r"]), float(ent["start"]), float(ent["end"]),
                  layer=layer, **over)
    elif kind in ("polyline", "polygon"):
        sheet.polyline(ent["points"], layer=layer,
                       close=(kind == "polygon" or bool(ent.get("close"))), **over)
    elif kind == "text":
        sheet.text(str(ent["text"]), ent["at"], height_mm=float(ent.get("height", 3.5)),
                   layer=layer, anchor=ent.get("anchor", "start"),
                   rotate_deg=float(ent.get("rotate", 0.0)), **over)
    elif kind == "centermark":
        # convenience: a centre cross for a hole/feature
        cx, cy = float(ent["center"][0]), float(ent["center"][1])
        s = float(ent.get("size", 5.0))
        sheet.line((cx - s, cy), (cx + s, cy), layer=ent.get("layer", "center"))
        sheet.line((cx, cy - s), (cx, cy + s), layer=ent.get("layer", "center"))
    else:
        raise ValueError(f"Unknown entity type {kind!r}")


def _layers_from_spec(spec: dict) -> dict[str, LayerStyle] | None:
    """Translate a spec 'layers' array into LayerStyle overrides."""
    layers = spec.get("layers")
    if not layers:
        return None
    out: dict[str, LayerStyle] = {}
    for ly in layers:
        name = ly["name"]
        out[name] = LayerStyle(
            name=name,
            color=ly.get("color", "#000000"),
            weight=float(ly.get("weight", 0.35)),
            dash=ly.get("dash"),
            description=ly.get("description", ""),
        )
    return out


def build_sheet(spec: dict) -> Sheet:
    """Construct and populate a :class:`Sheet` from a parsed spec dict."""
    sheet_spec = spec.get("sheet", {})
    size = sheet_spec.get("size", "A4")
    if isinstance(size, (list, tuple)):
        size = (float(size[0]), float(size[1]))
    margin = float(sheet_spec.get("margin", 10.0))

    sheet = Sheet(size=size, margin_mm=margin, layers=_layers_from_spec(spec))

    if sheet_spec.get("border", True):
        sheet.draw_border()

    tb_spec = spec.get("titleBlock")
    if tb_spec:
        tb = TitleBlock(
            title=tb_spec.get("title", "UNTITLED"),
            author=tb_spec.get("author", ""),
            date=tb_spec.get("date", ""),
            scale=tb_spec.get("scale", "1:1"),
            sheet=tb_spec.get("sheet", "1/1"),
            drawing_no=tb_spec.get("drawingNo", tb_spec.get("drawing_no", "")),
            company=tb_spec.get("company", ""),
            extra=tb_spec.get("extra", {}) or {},
        )
        sheet.draw_title_block(tb, width_mm=float(tb_spec.get("width", 180.0)))

    for ent in spec.get("entities", []):
        _render_entity(sheet, ent)

    for d in spec.get("dimensions", []):
        dim_lib.apply_dimension(sheet, d)

    return sheet


# --------------------------------------------------------------------------
# Rasterisation (optional, via cairosvg)
# --------------------------------------------------------------------------
def _rasterize(svg_path: str, want_png: bool, want_pdf: bool, dpi: int = 150) -> dict:
    produced: dict[str, str] = {}
    notes: list[str] = []
    if not (want_png or want_pdf):
        return {"produced": produced, "notes": notes}
    try:
        import cairosvg  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        notes.append(
            "cairosvg is not available, skipping PNG/PDF rasterisation. "
            "Install it with `pip install cairosvg` (Claude Code: add "
            "`--with cairosvg`). On macOS you also need the cairo system lib "
            "(`brew install cairo`). "
            f"(import error: {exc})"
        )
        return {"produced": produced, "notes": notes}

    import cairosvg
    base = os.path.splitext(svg_path)[0]
    if want_png:
        png = base + ".png"
        cairosvg.svg2png(url=svg_path, write_to=png, dpi=dpi)
        produced["png"] = os.path.abspath(png)
        print(f"[draft] rasterised PNG -> {produced['png']}", file=sys.stderr)
    if want_pdf:
        pdf = base + ".pdf"
        cairosvg.svg2pdf(url=svg_path, write_to=pdf)
        produced["pdf"] = os.path.abspath(pdf)
        print(f"[draft] rasterised PDF -> {produced['pdf']}", file=sys.stderr)
    return {"produced": produced, "notes": notes}


# --------------------------------------------------------------------------
# Demo spec -- a mechanical mounting plate
# --------------------------------------------------------------------------
def _demo_spec() -> dict:
    ox, oy = 50, 70      # plate lower-left in mm
    w, h = 200, 120
    plate_holes = [(ox + 20, oy + 20), (ox + w - 20, oy + 20),
                   (ox + 20, oy + h - 20), (ox + w - 20, oy + h - 20)]
    cx, cy = ox + w / 2, oy + h / 2

    entities: list[dict] = [
        # plate outline with rounded-ish corners drawn as a plain rect
        {"type": "rect", "x": ox, "y": oy, "w": w, "h": h, "layer": "visible"},
        # central large bore
        {"type": "circle", "center": [cx, cy], "r": 25, "layer": "visible"},
        {"type": "centermark", "center": [cx, cy], "size": 32},
    ]
    for hx, hy in plate_holes:
        entities.append({"type": "circle", "center": [hx, hy], "r": 7, "layer": "visible"})
        entities.append({"type": "centermark", "center": [hx, hy], "size": 11})

    dimensions = [
        {"type": "linear", "p1": [ox, oy], "p2": [ox + w, oy], "offset": -14},
        {"type": "linear", "p1": [ox, oy], "p2": [ox, oy + h], "offset": -14},
        {"type": "linear", "p1": [ox + 20, oy], "p2": [ox + w - 20, oy], "offset": -28},
        {"type": "linear", "p1": [ox, oy + 20], "p2": [ox, oy + h - 20], "offset": -28},
        {"type": "diameter", "center": [cx, cy], "r": 25, "angle": 130},
        {"type": "diameter", "center": [plate_holes[0][0], plate_holes[0][1]],
         "r": 7, "angle": 225, "text": "7 (x4)"},
    ]

    return {
        "sheet": {"size": "A3", "margin": 10, "border": True},
        "titleBlock": {
            "title": "MOUNTING PLATE", "author": "claude-cad", "date": "2026-06-29",
            "scale": "1:1", "sheet": "1/1", "drawingNo": "CC-DEMO-100",
            "company": "claude-cad sample", "width": 180,
            "extra": {"material": "AL 6082", "finish": "anodised"},
        },
        "layers": [
            {"name": "visible", "color": "#101010", "weight": 0.5},
            {"name": "center", "color": "#a02020", "weight": 0.25, "dash": "8,2,1.5,2"},
            {"name": "dimension", "color": "#0050b0", "weight": 0.25},
        ],
        "entities": entities,
        "dimensions": dimensions,
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="draft.py",
        description="Render a precision 2D engineering drawing (framed SVG with "
                    "title block, layers and dimensions) from a JSON spec.",
        epilog=(
            "Examples:\n"
            "  # built-in sample mechanical part\n"
            "  python scripts/draft.py --demo --out ./cad-output --png\n"
            "\n"
            "  # render your own spec to SVG + PDF\n"
            "  python scripts/draft.py --spec examples/bracket-drawing.json "
            "--out ./out --pdf\n"
            "\n"
            "Under Claude Code:\n"
            "  uv run --python 3.12 --with svgwrite --with cairosvg \\\n"
            "    \"${CLAUDE_PLUGIN_ROOT}/skills/svg-2d-drafting/scripts/draft.py\" \\\n"
            "    --spec \"${CLAUDE_PLUGIN_ROOT}/skills/svg-2d-drafting/examples/"
            "bracket-drawing.json\" --out ./cad-output --png\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--spec", help="path to the JSON drawing spec")
    ap.add_argument("--demo", action="store_true", help="render the built-in sample part")
    ap.add_argument("--out", default="./cad-output", help="output directory (default ./cad-output)")
    ap.add_argument("--name", help="base filename (without extension); "
                                   "defaults to the spec's drawingNo or 'drawing'")
    ap.add_argument("--png", action="store_true", help="also rasterise to PNG (needs cairosvg)")
    ap.add_argument("--pdf", action="store_true", help="also rasterise to PDF (needs cairosvg)")
    ap.add_argument("--dpi", type=int, default=150, help="PNG resolution in DPI (default 150)")
    args = ap.parse_args(argv)

    try:
        if not args.spec and not args.demo:
            ap.error("nothing to do: pass --spec FILE or --demo")

        if args.demo:
            spec = _demo_spec()
        else:
            spec_path = os.path.abspath(args.spec)
            if not os.path.isfile(spec_path):
                raise FileNotFoundError(f"spec file not found: {spec_path}")
            with open(spec_path, "r", encoding="utf-8") as fh:
                spec = json.load(fh)

        sheet = build_sheet(spec)

        # work out the output base name
        base = args.name
        if not base:
            base = (spec.get("titleBlock", {}) or {}).get("drawingNo") \
                or (spec.get("titleBlock", {}) or {}).get("drawing_no") \
                or ("demo-mounting-plate" if args.demo else "drawing")
        base = "".join(c if c.isalnum() or c in "-_." else "-" for c in str(base))

        os.makedirs(args.out, exist_ok=True)
        svg_path = os.path.abspath(os.path.join(args.out, base + ".svg"))
        sheet.save(svg_path)
        print(f"[draft] SVG -> {svg_path}  ({sheet.size_name}, "
              f"{sheet.width:g}x{sheet.height:g} mm)", file=sys.stderr)

        produced = {"svg": svg_path}
        raster = _rasterize(svg_path, args.png, args.pdf, dpi=args.dpi)
        produced.update(raster["produced"])

        summary = {
            "status": "ok",
            "produced": [v for v in produced.values()],
            "files": produced,
            "sheet": {
                "size": sheet.size_name,
                "width_mm": sheet.width,
                "height_mm": sheet.height,
            },
            "entities": len(spec.get("entities", [])),
            "dimensions": len(spec.get("dimensions", [])),
            "notes": raster["notes"],
        }
        print(json.dumps(summary, indent=2))
        return 0
    except Exception as exc:  # noqa: BLE001 -- fail loudly, nonzero exit
        print(f"ERROR: {exc}", file=sys.stderr)
        print(json.dumps({"status": "error", "message": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""dimension.py -- proper engineering dimensions for a :class:`_draw.Sheet`.

This module is *both* an importable library (used by ``draft.py`` to render a
spec's ``"dimensions"`` array) *and* a small CLI with a ``--demo`` that
annotates a simple shape so you can eyeball the output.

Dimension kinds supported
--------------------------
linear      horizontal or vertical distance between two points, with an
            offset dimension line, two extension lines, arrowheads at both
            ends and centred text (auto-measured unless ``text`` is given).
aligned     like linear but the dimension line is parallel to the two points
            (true distance), useful for sloped edges.
radial      a radius from a circle centre, leader from the centre to the arc
            with a single arrowhead and an ``R<value>`` label.
diameter    a full diameter line across a circle with arrowheads at both ends
            and a "⌀<value>" label.
angular     the angle between two rays from a shared vertex, drawn as an arc
            with arrowheads and a "<value>°" label.

All coordinates are in millimetres in the same Cartesian (Y-up, bottom-left
origin) space used by :class:`_draw.Sheet`. Dimensions are drawn on the
``"dimension"`` layer by default.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from typing import Sequence

# Allow running both as "python scripts/dimension.py" and as an import.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _draw import Sheet, TitleBlock  # noqa: E402


# --------------------------------------------------------------------------
# Geometry helpers
# --------------------------------------------------------------------------
def _unit(dx: float, dy: float) -> tuple[float, float]:
    n = math.hypot(dx, dy)
    if n == 0:
        return (1.0, 0.0)
    return (dx / n, dy / n)


def _fmt(value: float, decimals: int = 1, suffix: str = "") -> str:
    """Format a measurement, trimming a trailing ``.0`` for whole numbers."""
    s = f"{value:.{decimals}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return f"{s}{suffix}"


def _arrowhead(sheet: Sheet, tip: Sequence[float], direction: Sequence[float],
               layer: str, length: float = 2.8, width: float = 1.0) -> None:
    """Draw a solid filled arrowhead whose tip is at ``tip`` pointing along
    ``direction`` (a unit vector in mm space)."""
    ux, uy = _unit(direction[0], direction[1])
    # base centre is back along the direction
    bx = tip[0] - ux * length
    by = tip[1] - uy * length
    # perpendicular
    px, py = -uy, ux
    p1 = (bx + px * width / 2.0, by + py * width / 2.0)
    p2 = (bx - px * width / 2.0, by - py * width / 2.0)
    st = sheet._style(layer)
    sheet.polygon([tip, p1, p2], layer=layer, fill=st.color, stroke=st.color,
                  stroke_width=0.05)


# --------------------------------------------------------------------------
# Dimension primitives
# --------------------------------------------------------------------------
def linear(sheet: Sheet, p1: Sequence[float], p2: Sequence[float], offset: float = 10.0,
           orientation: str = "auto", text: str | None = None, layer: str = "dimension",
           text_height: float = 3.0, ext_gap: float = 1.5, ext_over: float = 2.0,
           decimals: int = 1) -> float:
    """Linear (horizontal/vertical) dimension between ``p1`` and ``p2``.

    ``offset`` is the signed perpendicular distance from the measured line to
    the dimension line (positive == above for horizontal, right for vertical).
    Returns the measured value (mm).
    """
    x1, y1 = float(p1[0]), float(p1[1])
    x2, y2 = float(p2[0]), float(p2[1])

    if orientation == "auto":
        orientation = "horizontal" if abs(x2 - x1) >= abs(y2 - y1) else "vertical"

    if orientation == "horizontal":
        value = abs(x2 - x1)
        dim_y = max(y1, y2) + offset if offset >= 0 else min(y1, y2) + offset
        a = (x1, dim_y)
        b = (x2, dim_y)
        # extension lines from the points up/down to (just past) the dim line
        for (px, py) in ((x1, y1), (x2, y2)):
            sgn = 1.0 if dim_y >= py else -1.0
            sheet.line((px, py + sgn * ext_gap), (px, dim_y + sgn * ext_over), layer=layer)
    elif orientation == "vertical":
        value = abs(y2 - y1)
        dim_x = max(x1, x2) + offset if offset >= 0 else min(x1, x2) + offset
        a = (dim_x, y1)
        b = (dim_x, y2)
        for (px, py) in ((x1, y1), (x2, y2)):
            sgn = 1.0 if dim_x >= px else -1.0
            sheet.line((px + sgn * ext_gap, py), (dim_x + sgn * ext_over, py), layer=layer)
    else:
        raise ValueError(f"orientation must be horizontal/vertical/auto, got {orientation!r}")

    _draw_dim_line_with_text(sheet, a, b, text or _fmt(value, decimals), layer, text_height)
    return value


def aligned(sheet: Sheet, p1: Sequence[float], p2: Sequence[float], offset: float = 10.0,
            text: str | None = None, layer: str = "dimension", text_height: float = 3.0,
            ext_gap: float = 1.5, ext_over: float = 2.0, decimals: int = 1) -> float:
    """Aligned dimension: dimension line parallel to the p1->p2 segment."""
    x1, y1 = float(p1[0]), float(p1[1])
    x2, y2 = float(p2[0]), float(p2[1])
    value = math.hypot(x2 - x1, y2 - y1)
    ux, uy = _unit(x2 - x1, y2 - y1)
    # perpendicular (left of direction)
    nx, ny = -uy, ux
    a = (x1 + nx * offset, y1 + ny * offset)
    b = (x2 + nx * offset, y2 + ny * offset)
    # extension lines from each endpoint out to the dimension line
    sheet.line((x1 + nx * ext_gap, y1 + ny * ext_gap),
               (a[0] + nx * ext_over, a[1] + ny * ext_over), layer=layer)
    sheet.line((x2 + nx * ext_gap, y2 + ny * ext_gap),
               (b[0] + nx * ext_over, b[1] + ny * ext_over), layer=layer)
    _draw_dim_line_with_text(sheet, a, b, text or _fmt(value, decimals), layer, text_height)
    return value


def diameter(sheet: Sheet, center: Sequence[float], r: float, angle_deg: float = 45.0,
             text: str | None = None, layer: str = "dimension", text_height: float = 3.0,
             decimals: int = 1) -> float:
    """Diameter dimension across a circle of radius ``r`` at ``angle_deg``."""
    cx, cy = float(center[0]), float(center[1])
    a = math.radians(angle_deg)
    ux, uy = math.cos(a), math.sin(a)
    p_a = (cx - ux * r, cy - uy * r)
    p_b = (cx + ux * r, cy + uy * r)
    sheet.line(p_a, p_b, layer=layer)
    _arrowhead(sheet, p_a, (-ux, -uy), layer)
    _arrowhead(sheet, p_b, (ux, uy), layer)
    label = text or _fmt(2 * r, decimals, suffix="")
    # Diameter symbol prefix. U+00D8 (LATIN CAPITAL LETTER O WITH STROKE) is
    # used instead of the "true" U+2300 diameter sign because it is present in
    # virtually every font, so it renders reliably across viewers / rasterisers.
    sheet.text("Ø" + label, (cx + ux * (r + 2), cy + uy * (r + 2)),
               height_mm=text_height, layer=layer, anchor="middle")
    return 2 * r


def radial(sheet: Sheet, center: Sequence[float], r: float, angle_deg: float = 45.0,
           text: str | None = None, layer: str = "dimension", text_height: float = 3.0,
           decimals: int = 1) -> float:
    """Radius dimension: leader from centre to the arc with one arrowhead."""
    cx, cy = float(center[0]), float(center[1])
    a = math.radians(angle_deg)
    ux, uy = math.cos(a), math.sin(a)
    tip = (cx + ux * r, cy + uy * r)
    sheet.line((cx, cy), tip, layer=layer)
    _arrowhead(sheet, tip, (ux, uy), layer)
    label = "R" + (text or _fmt(r, decimals))
    sheet.text(label, (cx + ux * (r + 2), cy + uy * (r + 2)),
               height_mm=text_height, layer=layer, anchor="middle")
    return r


def angular(sheet: Sheet, vertex: Sequence[float], p1: Sequence[float], p2: Sequence[float],
            radius: float = 15.0, text: str | None = None, layer: str = "dimension",
            text_height: float = 3.0, decimals: int = 1) -> float:
    """Angle between rays vertex->p1 and vertex->p2, drawn as a dimensioned arc."""
    vx, vy = float(vertex[0]), float(vertex[1])
    a1 = math.degrees(math.atan2(p1[1] - vy, p1[0] - vx))
    a2 = math.degrees(math.atan2(p2[1] - vy, p2[0] - vx))
    sweep = (a2 - a1) % 360.0
    if sweep > 180.0:  # take the smaller angle for the label/arc
        a1, a2 = a2, a1
        sweep = 360.0 - sweep
    # the dimension arc
    sheet.arc((vx, vy), radius, a1, a1 + sweep, layer=layer)
    # arrowheads tangent to the arc at each end
    for ang, sgn in ((a1, +1.0), (a1 + sweep, -1.0)):
        ar = math.radians(ang)
        tx, ty = vx + radius * math.cos(ar), vy + radius * math.sin(ar)
        # tangent direction (CCW = +90deg from radial); sign picks inward end
        tdir = (-math.sin(ar) * sgn, math.cos(ar) * sgn)
        _arrowhead(sheet, (tx, ty), tdir, layer)
    # label at the arc midpoint, pushed slightly outward
    mid = math.radians(a1 + sweep / 2.0)
    lx = vx + (radius + 4) * math.cos(mid)
    ly = vy + (radius + 4) * math.sin(mid)
    sheet.text(text or _fmt(sweep, decimals, suffix="°"), (lx, ly),
               height_mm=text_height, layer=layer, anchor="middle")
    return sweep


def _draw_dim_line_with_text(sheet: Sheet, a: Sequence[float], b: Sequence[float],
                             label: str, layer: str, text_height: float) -> None:
    """Draw the dimension line a->b with arrowheads at both ends and a centred,
    rotated label sitting just above the line."""
    ux, uy = _unit(b[0] - a[0], b[1] - a[1])
    sheet.line(a, b, layer=layer)
    _arrowhead(sheet, a, (-ux, -uy), layer)
    _arrowhead(sheet, b, (ux, uy), layer)
    mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
    # text rotation = line angle, kept upright (never upside-down)
    ang = math.degrees(math.atan2(uy, ux))
    if ang > 90 or ang < -90:
        ang += 180
    # offset the text perpendicular to the line so it doesn't sit on it
    nx, ny = -uy, ux
    off = text_height * 0.5 + 0.6
    sheet.text(label, (mx + nx * off, my + ny * off), height_mm=text_height,
               layer=layer, anchor="middle", rotate_deg=ang)


# --------------------------------------------------------------------------
# Spec dispatch -- used by draft.py for the "dimensions" array.
# --------------------------------------------------------------------------
_DISPATCH = {
    "linear": linear,
    "aligned": aligned,
    "diameter": diameter,
    "radial": radial,
    "angular": angular,
}


def apply_dimension(sheet: Sheet, dim: dict) -> float:
    """Render one dimension dict (from a spec). Returns the measured value.

    Recognised keys depend on ``type``:
      linear   : p1, p2, [offset], [orientation], [text], [decimals]
      aligned  : p1, p2, [offset], [text], [decimals]
      diameter : center, r, [angle], [text], [decimals]
      radial   : center, r, [angle], [text], [decimals]
      angular  : vertex, p1, p2, [radius], [text], [decimals]
    All accept an optional ``layer`` and ``textHeight``.
    """
    kind = dim.get("type", "linear")
    if kind not in _DISPATCH:
        raise ValueError(f"Unknown dimension type {kind!r}. "
                         f"Valid: {', '.join(_DISPATCH)}")
    common = {}
    if "layer" in dim:
        common["layer"] = dim["layer"]
    if "textHeight" in dim:
        common["text_height"] = float(dim["textHeight"])
    if "text" in dim:
        common["text"] = dim["text"]
    if "decimals" in dim:
        common["decimals"] = int(dim["decimals"])

    if kind in ("linear", "aligned"):
        kw = dict(common)
        if "offset" in dim:
            kw["offset"] = float(dim["offset"])
        if kind == "linear" and "orientation" in dim:
            kw["orientation"] = dim["orientation"]
        return _DISPATCH[kind](sheet, dim["p1"], dim["p2"], **kw)
    if kind in ("diameter", "radial"):
        kw = dict(common)
        if "angle" in dim:
            kw["angle_deg"] = float(dim["angle"])
        return _DISPATCH[kind](sheet, dim["center"], float(dim["r"]), **kw)
    # angular
    kw = dict(common)
    if "radius" in dim:
        kw["radius"] = float(dim["radius"])
    return angular(sheet, dim["vertex"], dim["p1"], dim["p2"], **kw)


# --------------------------------------------------------------------------
# CLI / demo
# --------------------------------------------------------------------------
def _demo(out_dir: str) -> dict:
    """Annotate a simple shape demonstrating every dimension kind."""
    sheet = Sheet("A4", margin_mm=10)
    sheet.draw_border()
    sheet.draw_title_block(TitleBlock(
        title="DIMENSION DEMO", author="claude-cad", date="2026-06-29",
        scale="1:1", sheet="1/1", drawing_no="DIM-001",
    ), width_mm=160)

    # a rectangular plate with a hole and a chamfer-like sloped edge
    ox, oy = 40, 90
    w, h = 120, 70
    sheet.polygon([(ox, oy), (ox + w, oy), (ox + w, oy + h - 20),
                   (ox + w - 20, oy + h), (ox, oy + h)], layer="visible")
    hole_c = (ox + 35, oy + 35)
    sheet.circle(hole_c, 12, layer="visible")
    sheet.line((hole_c[0] - 16, hole_c[1]), (hole_c[0] + 16, hole_c[1]), layer="center")
    sheet.line((hole_c[0], hole_c[1] - 16), (hole_c[0], hole_c[1] + 16), layer="center")

    # dimensions: width (linear-h), height (linear-v), aligned chamfer, dia, radius, angle
    linear(sheet, (ox, oy), (ox + w, oy), offset=-12)             # bottom width
    linear(sheet, (ox, oy), (ox, oy + h), offset=-12)             # left height
    aligned(sheet, (ox + w, oy + h - 20), (ox + w - 20, oy + h), offset=8)  # chamfer
    diameter(sheet, hole_c, 12, angle_deg=135)                    # hole diameter
    radial(sheet, hole_c, 12, angle_deg=-45)                      # hole radius (illustrative)
    angular(sheet, (ox + w, oy + h - 20), (ox + w, oy), (ox + w - 20, oy + h), radius=18)

    os.makedirs(out_dir, exist_ok=True)
    svg_path = os.path.abspath(os.path.join(out_dir, "dimension-demo.svg"))
    sheet.save(svg_path)
    return {"svg": svg_path, "sheet": "A4", "dimensions": 6}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="dimension.py",
        description="Add engineering dimensions (linear/aligned/radial/diameter/"
                    "angular) to a 2D drafting sheet, or run a --demo.",
        epilog=(
            "Examples:\n"
            "  # render the built-in demo of all dimension kinds\n"
            "  python scripts/dimension.py --demo --out ./cad-output\n"
            "\n"
            "  # apply dimensions from a JSON array to a fresh A3 sheet\n"
            "  python scripts/dimension.py --dims dims.json --sheet A3 --out ./out\n"
            "\n"
            "Under Claude Code use:\n"
            "  uv run --python 3.12 --with svgwrite "
            "\"${CLAUDE_PLUGIN_ROOT}/skills/svg-2d-drafting/scripts/dimension.py\" --demo\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--demo", action="store_true", help="render the built-in demo shape")
    ap.add_argument("--dims", help="path to a JSON file holding a dimensions array")
    ap.add_argument("--sheet", default="A4", help="paper size for --dims mode (default A4)")
    ap.add_argument("--out", default="./cad-output", help="output directory (default ./cad-output)")
    args = ap.parse_args(argv)

    try:
        if args.demo:
            result = _demo(args.out)
            print(f"[dimension] demo written -> {result['svg']}", file=sys.stderr)
            print(json.dumps({"status": "ok", "produced": [result["svg"]], **result}))
            return 0

        if args.dims:
            with open(args.dims, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            dims = data["dimensions"] if isinstance(data, dict) else data
            sheet = Sheet(args.sheet, margin_mm=10)
            sheet.draw_border()
            values = [apply_dimension(sheet, d) for d in dims]
            os.makedirs(args.out, exist_ok=True)
            svg_path = os.path.abspath(os.path.join(args.out, "dimensions.svg"))
            sheet.save(svg_path)
            print(f"[dimension] {len(values)} dimensions -> {svg_path}", file=sys.stderr)
            print(json.dumps({"status": "ok", "produced": [svg_path],
                              "count": len(values), "values": values}))
            return 0

        ap.error("nothing to do: pass --demo or --dims FILE")
    except Exception as exc:  # noqa: BLE001 -- fail loudly with a useful message
        print(f"ERROR: {exc}", file=sys.stderr)
        print(json.dumps({"status": "error", "message": str(exc)}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""_draw.py -- a tiny precision-2D drafting toolkit on top of svgwrite.

This is a *helper library*, not a CLI. It is imported by draft.py (and
dimension.py). It provides a thin :class:`Sheet` wrapper around an
``svgwrite.Drawing`` that:

  * works in **millimetres** (the SVG ``width``/``height`` carry the ``mm``
    unit while the ``viewBox`` maps 1 user-unit == 1 mm, so a 210 mm A4 sheet
    really measures 210 mm when printed / opened in a CAD-aware viewer);
  * **flips the Y axis** so that, like every drafting board / CAD program,
    Y grows *upwards* and the origin sits at the bottom-left corner of the
    sheet -- callers therefore think in normal Cartesian mm coordinates;
  * organises geometry into named **layer** groups, each with a default
    colour, line weight and dash pattern (the usual visible / hidden /
    centre / dimension / construction families);
  * stamps a configurable **sheet border** and **title block** (title,
    author, date, scale, sheet, drawing-no, plus free-form extra rows);
  * exposes the common drafting **primitives** -- line, rect, circle, arc,
    polyline, polygon and text -- all taking mm coordinates.

Everything here is pure Python + svgwrite, so it runs anywhere svgwrite
installs (no system binaries required).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Sequence

try:
    import svgwrite
except ImportError as exc:  # pragma: no cover - guidance path
    raise SystemExit(
        "ERROR: the 'svgwrite' package is required.\n"
        "  Claude Code:  uv run --python 3.12 --with svgwrite <script> ...\n"
        "  Portable:     pip install svgwrite\n"
        f"(import failed: {exc})"
    )


# --------------------------------------------------------------------------
# Standard ISO 216 sheet sizes (landscape orientation), width x height in mm.
# --------------------------------------------------------------------------
PAPER_SIZES_MM: dict[str, tuple[float, float]] = {
    "A0": (1189.0, 841.0),
    "A1": (841.0, 594.0),
    "A2": (594.0, 420.0),
    "A3": (420.0, 297.0),
    "A4": (297.0, 210.0),  # landscape A4 (210 high x 297 wide)
    "A5": (210.0, 148.0),
}


# --------------------------------------------------------------------------
# Layer presets -- drafting line conventions (ISO 128 inspired).
# weight = stroke width in mm; dash = svg dasharray string in mm or None.
# --------------------------------------------------------------------------
@dataclass
class LayerStyle:
    name: str
    color: str = "#000000"
    weight: float = 0.35      # mm
    dash: str | None = None   # e.g. "4,2" for hidden; None == solid
    description: str = ""


DEFAULT_LAYERS: dict[str, LayerStyle] = {
    # Thick continuous -- visible outlines / part edges.
    "visible": LayerStyle("visible", "#101010", 0.50, None, "Visible edges (continuous, thick)"),
    # Thin dashed -- hidden edges.
    "hidden": LayerStyle("hidden", "#404040", 0.30, "3,2", "Hidden edges (dashed, thin)"),
    # Thin long-short dash -- centre lines / axes.
    "center": LayerStyle("center", "#a02020", 0.25, "8,2,1.5,2", "Centre lines (chain, thin)"),
    # Thin continuous -- dimensions, extension lines, leaders.
    "dimension": LayerStyle("dimension", "#0050b0", 0.25, None, "Dimensions & extension lines (thin)"),
    # Very thin continuous -- construction / hatching / phantom.
    "construction": LayerStyle("construction", "#909090", 0.18, "1,1", "Construction / hatch (very thin)"),
    # Sheet frame & title block.
    "border": LayerStyle("border", "#000000", 0.70, None, "Sheet border & title block (thick)"),
    # Annotations / notes.
    "text": LayerStyle("text", "#101010", 0.25, None, "Text & notes"),
}


@dataclass
class TitleBlock:
    """Fields rendered in the bottom-right title block."""
    title: str = "UNTITLED DRAWING"
    author: str = ""
    date: str = ""
    scale: str = "1:1"
    sheet: str = "1/1"
    drawing_no: str = ""
    company: str = ""
    extra: dict[str, str] = field(default_factory=dict)


class Sheet:
    """A drafting sheet in millimetres with layers, border and title block.

    Parameters
    ----------
    size:
        Either a paper-size key in :data:`PAPER_SIZES_MM` (case-insensitive)
        or an explicit ``(width_mm, height_mm)`` tuple for a custom sheet.
    margin_mm:
        Distance from the paper edge to the inner drawing frame.
    layers:
        Optional mapping of layer-name -> :class:`LayerStyle` to override or
        extend :data:`DEFAULT_LAYERS`.
    """

    def __init__(
        self,
        size: str | tuple[float, float] = "A4",
        margin_mm: float = 10.0,
        layers: dict[str, LayerStyle] | None = None,
    ) -> None:
        if isinstance(size, str):
            key = size.strip().upper()
            if key not in PAPER_SIZES_MM:
                raise ValueError(
                    f"Unknown paper size '{size}'. "
                    f"Known: {', '.join(PAPER_SIZES_MM)} or give a (w,h) tuple in mm."
                )
            self.width, self.height = PAPER_SIZES_MM[key]
            self.size_name = key
        else:
            self.width, self.height = float(size[0]), float(size[1])
            self.size_name = f"{self.width:g}x{self.height:g}"

        self.margin = float(margin_mm)

        # Merge layer styles (defaults first, then caller overrides).
        self.layers: dict[str, LayerStyle] = dict(DEFAULT_LAYERS)
        if layers:
            self.layers.update(layers)

        # Create the SVG drawing. Physical size carries the mm unit; the
        # viewBox uses bare numbers so 1 user unit == 1 mm.
        self.dwg = svgwrite.Drawing(
            size=(f"{self.width:g}mm", f"{self.height:g}mm"),
            viewBox=f"0 0 {self.width:g} {self.height:g}",
        )
        # White paper background so PNG/PDF exports are not transparent.
        self.dwg.add(
            self.dwg.rect(insert=(0, 0), size=(self.width, self.height), fill="white")
        )

        # One <g> per layer. We keep them in a dict and add lazily so layer
        # order in the SVG follows first-use order, which is fine for print.
        self._groups: dict[str, "svgwrite.container.Group"] = {}

    # -- coordinate helpers -------------------------------------------------
    def _y(self, y: float) -> float:
        """Flip a Cartesian (bottom-left origin) Y into SVG (top-left) space."""
        return self.height - y

    def _pt(self, p: Sequence[float]) -> tuple[float, float]:
        return (float(p[0]), self._y(float(p[1])))

    # -- layer plumbing -----------------------------------------------------
    def layer(self, name: str) -> "svgwrite.container.Group":
        """Return (creating on first use) the <g> group for ``name``."""
        if name not in self._groups:
            grp = self.dwg.g(id=f"layer-{name}")
            self._groups[name] = grp
            self.dwg.add(grp)
        return self._groups[name]

    def _style(self, name: str) -> LayerStyle:
        if name not in self.layers:
            # Unknown layer -> fall back to a sane thin black style.
            self.layers[name] = LayerStyle(name)
        return self.layers[name]

    def _stroke_kwargs(self, layer: str, **overrides) -> dict:
        st = self._style(layer)
        kwargs = dict(
            stroke=overrides.pop("stroke", st.color),
            stroke_width=overrides.pop("stroke_width", st.weight),
            fill=overrides.pop("fill", "none"),
        )
        dash = overrides.pop("dash", st.dash)
        if dash:
            kwargs["stroke_dasharray"] = dash
        # round caps/joins look cleaner on technical line work
        kwargs.setdefault("stroke_linecap", "round")
        kwargs.setdefault("stroke_linejoin", "round")
        kwargs.update(overrides)
        return kwargs

    # -- primitives (all coordinates in mm, Cartesian) ----------------------
    def line(self, p1: Sequence[float], p2: Sequence[float], layer: str = "visible", **kw):
        el = self.dwg.line(start=self._pt(p1), end=self._pt(p2), **self._stroke_kwargs(layer, **kw))
        self.layer(layer).add(el)
        return el

    def rect(self, x: float, y: float, w: float, h: float, layer: str = "visible",
             rx: float = 0.0, **kw):
        """Rectangle with lower-left corner at (x, y) and size (w, h) in mm."""
        el = self.dwg.rect(
            insert=self._pt((x, y + h)),  # svg insert is the top-left corner
            size=(w, h),
            rx=rx or None,
            ry=rx or None,
            **self._stroke_kwargs(layer, **kw),
        )
        self.layer(layer).add(el)
        return el

    def circle(self, center: Sequence[float], r: float, layer: str = "visible", **kw):
        el = self.dwg.circle(center=self._pt(center), r=r, **self._stroke_kwargs(layer, **kw))
        self.layer(layer).add(el)
        return el

    def arc(self, center: Sequence[float], r: float, start_deg: float, end_deg: float,
            layer: str = "visible", large: bool | None = None, **kw):
        """Circular arc CCW from ``start_deg`` to ``end_deg`` (math angles, 0=+X)."""
        cx, cy = float(center[0]), float(center[1])
        a0 = math.radians(start_deg)
        a1 = math.radians(end_deg)
        sweep = (end_deg - start_deg) % 360.0
        large_flag = (sweep > 180.0) if large is None else bool(large)
        sx, sy = cx + r * math.cos(a0), cy + r * math.sin(a0)
        ex, ey = cx + r * math.cos(a1), cy + r * math.sin(a1)
        msx, msy = self._pt((sx, sy))
        mex, mey = self._pt((ex, ey))
        # In flipped (SVG y-down) space a math-CCW arc draws with sweep-flag 0.
        large_arc = 1 if large_flag else 0
        sweep_flag = 0
        # Build the path data string directly to avoid svgwrite's push() leading
        # space, which trips its strict 'd' attribute validation.
        d = (f"M {msx:.4f},{msy:.4f} "
             f"A {r:.4f},{r:.4f} 0 {large_arc},{sweep_flag} {mex:.4f},{mey:.4f}")
        p = self.dwg.path(d=d, **self._stroke_kwargs(layer, **kw))
        self.layer(layer).add(p)
        return p

    def polyline(self, pts: Iterable[Sequence[float]], layer: str = "visible",
                 close: bool = False, **kw):
        points = [self._pt(p) for p in pts]
        if close:
            el = self.dwg.polygon(points=points, **self._stroke_kwargs(layer, **kw))
        else:
            el = self.dwg.polyline(points=points, **self._stroke_kwargs(layer, **kw))
        self.layer(layer).add(el)
        return el

    def polygon(self, pts: Iterable[Sequence[float]], layer: str = "visible", **kw):
        return self.polyline(pts, layer=layer, close=True, **kw)

    def text(self, s: str, at: Sequence[float], height_mm: float = 3.5,
             layer: str = "text", anchor: str = "start", baseline: str = "alphabetic",
             rotate_deg: float = 0.0, **kw):
        """Place text. ``height_mm`` is the cap/font height in mm."""
        st = self._style(layer)
        x, y = self._pt(at)
        attrs = dict(
            insert=(x, y),
            font_size=f"{height_mm:g}",
            font_family=kw.pop("font_family", "Helvetica, Arial, sans-serif"),
            fill=kw.pop("fill", st.color),
            text_anchor=anchor,
            dominant_baseline=baseline,
        )
        if rotate_deg:
            attrs["transform"] = f"rotate({-rotate_deg} {x} {y})"  # CCW in math space
        attrs.update(kw)
        el = self.dwg.text(s, **attrs)
        self.layer(layer).add(el)
        return el

    # -- frame & title block ------------------------------------------------
    def draw_border(self) -> None:
        """Draw the inner drawing frame inset by ``margin`` from the paper."""
        m = self.margin
        self.rect(m, m, self.width - 2 * m, self.height - 2 * m, layer="border")

    def draw_title_block(self, tb: TitleBlock, width_mm: float = 180.0,
                         row_mm: float = 8.0) -> dict:
        """Stamp a title block in the bottom-right corner of the frame.

        Returns a dict describing the block's bounding box (mm) for callers
        that want to keep geometry clear of it.
        """
        m = self.margin
        bw = min(width_mm, self.width - 2 * m)
        # Rows, bottom-to-top: drawing-no | scale+sheet | author+date | title
        labels = [
            [("TITLE", tb.title)],
            [("DRAWN", tb.author), ("DATE", tb.date)],
            [("SCALE", tb.scale), ("SHEET", tb.sheet)],
            [("DWG No.", tb.drawing_no), ("SIZE", self.size_name)],
        ]
        # Add company row on top if present.
        if tb.company:
            labels.append([("COMPANY", tb.company)])
        # Append any extra fields, two per row.
        extra_items = list(tb.extra.items())
        for i in range(0, len(extra_items), 2):
            labels.append([(k.upper(), v) for k, v in extra_items[i:i + 2]])

        n_rows = len(labels)
        bh = n_rows * row_mm
        bx = self.width - m - bw      # left edge of block
        by = m                        # bottom edge of block (Cartesian)

        # Outer box (thick).
        self.rect(bx, by, bw, bh, layer="border")

        # Draw each row from the bottom up.
        for r, cells in enumerate(labels):
            row_y = by + r * row_mm
            # horizontal divider above this row (except the very top)
            if r < n_rows - 1:
                self.line((bx, row_y + row_mm), (bx + bw, row_y + row_mm),
                          layer="border", stroke_width=0.30)
            n = len(cells)
            cell_w = bw / n
            for c, (label, value) in enumerate(cells):
                cx = bx + c * cell_w
                if c > 0:
                    self.line((cx, row_y), (cx, row_y + row_mm),
                              layer="border", stroke_width=0.30)
                # small label, top-left of cell
                self.text(label, (cx + 1.5, row_y + row_mm - 2.4),
                          height_mm=2.0, layer="text", fill="#606060")
                # value, slightly larger, baseline near bottom of cell
                vh = 3.6 if label == "TITLE" else 3.0
                self.text(str(value), (cx + 1.5, row_y + 1.6),
                          height_mm=vh, layer="text")

        return {"x": bx, "y": by, "w": bw, "h": bh}

    # -- output -------------------------------------------------------------
    def tostring(self) -> str:
        return self.dwg.tostring()

    def save(self, path: str) -> str:
        self.dwg.saveas(path, pretty=True)
        return path


# Convenience export used by the CLIs.
__all__ = ["Sheet", "LayerStyle", "TitleBlock", "DEFAULT_LAYERS", "PAPER_SIZES_MM"]

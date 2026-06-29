#!/usr/bin/env python3
"""Horizontal cross-section previews of a mesh (quick layer/orientation check).

Takes one or more horizontal (Z-normal) sections through the mesh. For each
section it reports the enclosed area and outline perimeter, and exports both an
SVG and a PNG (matplotlib) of the outline(s). Handy to sanity-check a model's
orientation and where it is solid vs. hollow before slicing for real.

Units assumed to be millimetres.
"""

from __future__ import annotations

import argparse
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _mesh import (  # noqa: E402
    die,
    dump_json,
    ensure_out,
    eprint,
    load_mesh,
    _r,
)


def make_demo_mesh() -> trimesh.Trimesh:
    """A demo solid that produces interesting sections: box minus a hole."""
    box = trimesh.creation.box(extents=(40.0, 30.0, 20.0))
    cyl = trimesh.creation.cylinder(radius=6.0, height=60.0)
    try:
        holed = box.difference(cyl)
        if isinstance(holed, trimesh.Trimesh) and len(holed.faces) > 0:
            return holed
    except Exception:  # noqa: BLE001
        pass
    return box


def choose_heights(mesh: trimesh.Trimesh, z: "float | None",
                   layers: "int | None") -> list[float]:
    """Decide which Z heights to section at, given --z or --layers."""
    zmin, zmax = float(mesh.bounds[0][2]), float(mesh.bounds[1][2])
    span = zmax - zmin
    if span <= 0:
        die("mesh has zero Z extent; cannot section.")

    if z is not None:
        if z <= zmin or z >= zmax:
            eprint(f"WARNING: --z {z} is outside the mesh Z range "
                   f"[{zmin:.3f}, {zmax:.3f}]; section may be empty.")
        return [z]

    n = layers if layers else 5
    if n < 1:
        die("--layers must be >= 1")
    # Evenly spaced heights, nudged inward so we don't graze the top/bottom face.
    pad = span * 0.02
    return list(np.linspace(zmin + pad, zmax - pad, n))


def section_at(mesh: trimesh.Trimesh, height: float):
    """Return the (Path2D, area, perimeter) for a Z-section at *height*."""
    section = mesh.section(plane_origin=[0, 0, height], plane_normal=[0, 0, 1])
    if section is None:
        return None, 0.0, 0.0
    # to_2D() (current API) / to_planar() (older) -> Path2D + to-3D transform.
    to_2d = getattr(section, "to_2D", None) or getattr(section, "to_planar")
    planar, _transform = to_2d()
    area = float(planar.area) if planar.area is not None else 0.0
    perimeter = float(planar.length) if planar.length is not None else 0.0
    return planar, area, perimeter


def export_svg(planar, path: str) -> None:
    """Export a 2D section path as SVG (uses trimesh's built-in SVG export)."""
    try:
        svg = trimesh.path.exchange.svg_io.export_svg(planar)
    except Exception as exc:  # noqa: BLE001
        die(f"SVG export failed: {exc}")
    with open(path, "w") as fh:
        fh.write(svg)


def export_png(planar, path: str, title: str) -> None:
    """Render the section outline to a PNG with matplotlib."""
    try:
        import matplotlib
        matplotlib.use("Agg")  # headless / no display required
        import matplotlib.pyplot as plt
    except Exception as exc:  # noqa: BLE001
        die("matplotlib is required for PNG previews. Install with "
            f"'pip install matplotlib'. ({exc})")

    fig, ax = plt.subplots(figsize=(5, 5))
    for entity in planar.entities:
        pts = planar.vertices[entity.points]
        ax.plot(pts[:, 0], pts[:, 1], color="#1f77b4", linewidth=1.5)
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_title(title)
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm)")
    ax.grid(True, linestyle=":", alpha=0.4)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Horizontal cross-section previews of a mesh (units: mm).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python scripts/slice_preview.py --file part.stl --layers 5\n"
            "  python scripts/slice_preview.py --file part.stl --z 10.0\n"
            "  python scripts/slice_preview.py --demo --out /tmp/mesh-smoke\n"
        ),
    )
    parser.add_argument("--file", help="Path to the input mesh.")
    parser.add_argument("--demo", action="store_true",
                        help="Use a built-in demo mesh.")
    parser.add_argument("--out", default="./cad-output",
                        help="Output directory (default: ./cad-output).")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--z", type=float, default=None,
                       help="Single section height in mm.")
    group.add_argument("--layers", type=int, default=None,
                       help="Number of evenly spaced sections (default 5).")
    args = parser.parse_args()

    if not args.demo and not args.file:
        parser.error("provide --file <mesh> or --demo")

    out_dir = ensure_out(args.out)

    if args.demo:
        eprint("Building demo mesh (box with a through-hole)...")
        mesh = make_demo_mesh()
        base = "demo"
    else:
        eprint(f"Loading {args.file} ...")
        mesh = load_mesh(args.file)
        base = os.path.splitext(os.path.basename(args.file))[0]

    heights = choose_heights(mesh, args.z, args.layers)
    eprint(f"Sectioning at {len(heights)} height(s): "
           f"{[round(h, 3) for h in heights]}")

    sections = []
    for i, h in enumerate(heights):
        planar, area, perimeter = section_at(mesh, h)
        if planar is None or len(planar.entities) == 0:
            eprint(f"  layer {i} z={h:.3f}: empty section, skipping")
            sections.append({
                "index": i, "z_mm": _r(h), "empty": True,
                "area_mm2": 0.0, "perimeter_mm": 0.0,
                "svg": None, "png": None,
            })
            continue

        tag = f"{base}_z{h:.3f}".replace("-", "neg")
        svg_path = os.path.join(out_dir, f"{tag}.svg")
        png_path = os.path.join(out_dir, f"{tag}.png")
        export_svg(planar, svg_path)
        export_png(planar, png_path, title=f"Section z={h:.2f} mm")
        eprint(f"  layer {i} z={h:.3f}: area={area:.2f} mm^2 "
               f"perim={perimeter:.2f} mm -> {os.path.basename(svg_path)}, "
               f"{os.path.basename(png_path)}")
        sections.append({
            "index": i,
            "z_mm": _r(h),
            "empty": False,
            "area_mm2": _r(area),
            "perimeter_mm": _r(perimeter),
            "svg": os.path.abspath(svg_path),
            "png": os.path.abspath(png_path),
        })

    summary = {
        "source": "<demo>" if args.demo else os.path.abspath(args.file),
        "units": "mm",
        "z_range_mm": [_r(float(mesh.bounds[0][2])), _r(float(mesh.bounds[1][2]))],
        "n_sections": len(sections),
        "sections": sections,
        "output_dir": out_dir,
    }
    dump_json(summary)


if __name__ == "__main__":
    main()

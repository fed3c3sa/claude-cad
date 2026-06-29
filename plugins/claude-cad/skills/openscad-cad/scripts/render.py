#!/usr/bin/env python3
"""Render PNG preview(s) of an OpenSCAD model from one or more camera views.

Uses OpenSCAD's --camera presets (via --viewall/--autocenter + rotation) and
--imgsize to produce one PNG per requested view. If the binary is missing,
prints clean install-guidance JSON and exits nonzero.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _openscad import (  # noqa: E402
    OpenScadNotFound,
    emit_install_guidance,
    ensure_out_dir,
    find_openscad,
    run_openscad,
)


# Each preset is the (rot_x, rot_y, rot_z) Euler triple OpenSCAD's --camera
# gimbal form accepts. We pair it with --viewall --autocenter so the model is
# framed regardless of its absolute coordinates. The translate + distance fields
# are left at 0 / "auto" because --viewall recomputes framing.
VIEW_PRESETS = {
    # name: (rot_x, rot_y, rot_z)
    "iso": (55, 0, 25),
    "front": (90, 0, 0),
    "back": (90, 0, 180),
    "top": (0, 0, 0),
    "bottom": (180, 0, 0),
    "left": (90, 0, 90),
    "right": (90, 0, 270),
}


def parse_size(value: str):
    """Parse a WIDTHxHEIGHT string into (width, height) ints."""
    try:
        w_str, h_str = value.lower().split("x", 1)
        w, h = int(w_str), int(h_str)
        if w <= 0 or h <= 0:
            raise ValueError
        return w, h
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Invalid --size '{value}'. Use WIDTHxHEIGHT, e.g. 1024x768."
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Render PNG previews of an OpenSCAD model from camera presets.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python scripts/render.py --file examples/box.scad\n"
            "  python scripts/render.py --file model.scad --views iso,front,top --size 1280x960\n"
            f"\nAvailable views: {', '.join(VIEW_PRESETS)}\n"
        ),
    )
    parser.add_argument("--file", required=True, help="Path to the .scad model to render.")
    parser.add_argument(
        "--views",
        default="iso",
        help="Comma-separated view names (default: iso). "
        f"Options: {', '.join(VIEW_PRESETS)}.",
    )
    parser.add_argument(
        "--size",
        default="1024x768",
        type=parse_size,
        help="Image size as WIDTHxHEIGHT (default: 1024x768).",
    )
    parser.add_argument(
        "--colorscheme",
        default="Cornfield",
        help="OpenSCAD color scheme name (default: Cornfield).",
    )
    parser.add_argument(
        "--out",
        default="./cad-output",
        help="Output directory for PNGs (default: ./cad-output).",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    scad_file = os.path.abspath(args.file)
    if not os.path.isfile(scad_file):
        print(json.dumps({"ok": False, "error": "file_not_found", "file": scad_file}, indent=2))
        print(f"Model file not found: {scad_file}", file=sys.stderr)
        return 2

    views = [v.strip() for v in args.views.split(",") if v.strip()]
    unknown = [v for v in views if v not in VIEW_PRESETS]
    if unknown:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "unknown_views",
                    "unknown": unknown,
                    "available": list(VIEW_PRESETS),
                },
                indent=2,
            )
        )
        print(f"Unknown view(s): {', '.join(unknown)}", file=sys.stderr)
        return 2

    try:
        find_openscad()
    except OpenScadNotFound:
        return emit_install_guidance({"file": scad_file, "views": views})

    out_dir = ensure_out_dir(args.out)
    width, height = args.size
    base = os.path.splitext(os.path.basename(scad_file))[0]

    produced = []
    failures = []
    for view in views:
        rot_x, rot_y, rot_z = VIEW_PRESETS[view]
        png_path = os.path.join(out_dir, f"{base}_{view}.png")
        # --camera gimbal form: tx,ty,tz,rx,ry,rz,distance. With --viewall +
        # --autocenter, translation/distance are auto-fit, so we pass zeros and
        # let OpenSCAD frame the model; only the rotation matters for the view.
        camera = f"0,0,0,{rot_x},{rot_y},{rot_z},0"
        scad_args = [
            "-o", png_path,
            "--camera", camera,
            "--viewall",
            "--autocenter",
            "--imgsize", f"{width},{height}",
            "--colorscheme", args.colorscheme,
            scad_file,
        ]
        proc = run_openscad(scad_args)
        if proc.returncode == 0 and os.path.isfile(png_path):
            produced.append(os.path.abspath(png_path))
        else:
            failures.append(
                {
                    "view": view,
                    "returncode": proc.returncode,
                    "stderr": proc.stderr.strip(),
                }
            )

    ok = bool(produced) and not failures
    result = {
        "ok": ok,
        "file": scad_file,
        "size": {"width": width, "height": height},
        "views": views,
        "produced": produced,
        "failures": failures,
    }
    print(json.dumps(result, indent=2))

    if not produced:
        print("No previews were produced.", file=sys.stderr)
        return 1
    if failures:
        print(f"Produced {len(produced)} preview(s); {len(failures)} view(s) failed.", file=sys.stderr)
        return 1
    print(f"Produced {len(produced)} preview(s) in {out_dir}.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

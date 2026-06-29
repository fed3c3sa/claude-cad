#!/usr/bin/env python3
"""Export an OpenSCAD model to one or more 3D/2D formats.

3D formats (from a solid model): stl, 3mf, off, csg.
2D formats (from a 2D model, typically via projection()): dxf, svg.

Each format is produced with `openscad -o out.<fmt> model.scad`. If the binary
is missing, prints clean install-guidance JSON and exits nonzero.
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


# Supported export formats grouped by dimensionality. The 2D formats require the
# model's top-level geometry to be 2D (e.g. produced by projection() or 2D
# primitives); exporting a 3D solid to dxf/svg will error in OpenSCAD.
FORMATS_3D = {"stl", "3mf", "off", "csg"}
FORMATS_2D = {"dxf", "svg"}
ALL_FORMATS = FORMATS_3D | FORMATS_2D


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Export an OpenSCAD model to 3D (stl/3mf/off/csg) or 2D (dxf/svg) formats.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python scripts/export.py --file examples/box.scad --format stl\n"
            "  python scripts/export.py --file examples/box.scad --format stl,3mf,off\n"
            "  python scripts/export.py --file examples/plate2d.scad --format dxf,svg\n"
            f"\n3D formats: {', '.join(sorted(FORMATS_3D))}\n"
            f"2D formats: {', '.join(sorted(FORMATS_2D))} (model geometry must be 2D)\n"
        ),
    )
    parser.add_argument("--file", required=True, help="Path to the .scad model to export.")
    parser.add_argument(
        "--format",
        required=True,
        help="Comma-separated formats. "
        f"3D: {', '.join(sorted(FORMATS_3D))}. 2D: {', '.join(sorted(FORMATS_2D))}.",
    )
    parser.add_argument(
        "--out",
        default="./cad-output",
        help="Output directory for exported files (default: ./cad-output).",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    scad_file = os.path.abspath(args.file)
    if not os.path.isfile(scad_file):
        print(json.dumps({"ok": False, "error": "file_not_found", "file": scad_file}, indent=2))
        print(f"Model file not found: {scad_file}", file=sys.stderr)
        return 2

    formats = [f.strip().lower() for f in args.format.split(",") if f.strip()]
    unknown = [f for f in formats if f not in ALL_FORMATS]
    if unknown:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": "unknown_formats",
                    "unknown": unknown,
                    "available": sorted(ALL_FORMATS),
                },
                indent=2,
            )
        )
        print(f"Unknown format(s): {', '.join(unknown)}", file=sys.stderr)
        return 2

    try:
        find_openscad()
    except OpenScadNotFound:
        return emit_install_guidance({"file": scad_file, "formats": formats})

    out_dir = ensure_out_dir(args.out)
    base = os.path.splitext(os.path.basename(scad_file))[0]

    produced = []
    failures = []
    for fmt in formats:
        out_path = os.path.join(out_dir, f"{base}.{fmt}")
        # OpenSCAD infers the export format from the output file extension.
        proc = run_openscad(["-o", out_path, scad_file])
        if proc.returncode == 0 and os.path.isfile(out_path):
            entry = {
                "format": fmt,
                "path": os.path.abspath(out_path),
                "bytes": os.path.getsize(out_path),
                "kind": "2D" if fmt in FORMATS_2D else "3D",
            }
            produced.append(entry)
        else:
            failures.append(
                {
                    "format": fmt,
                    "returncode": proc.returncode,
                    "stderr": proc.stderr.strip(),
                }
            )

    ok = bool(produced) and not failures
    result = {
        "ok": ok,
        "file": scad_file,
        "formats": formats,
        "produced": produced,
        "failures": failures,
    }
    print(json.dumps(result, indent=2))

    if not produced:
        print("No files were exported.", file=sys.stderr)
        return 1
    if failures:
        print(
            f"Exported {len(produced)} file(s); {len(failures)} format(s) failed "
            "(2D formats require 2D geometry, e.g. projection()).",
            file=sys.stderr,
        )
        return 1
    print(f"Exported {len(produced)} file(s) to {out_dir}.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

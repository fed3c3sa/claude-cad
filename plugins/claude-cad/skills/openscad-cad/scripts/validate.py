#!/usr/bin/env python3
"""Compile-check (validate) an OpenSCAD model.

Compiles the model to a throwaway CSG file with --hardwarnings so any warning is
escalated to a failure. Reports success/failure plus captured warnings as JSON.
If the OpenSCAD binary is missing, prints clean install-guidance JSON and exits
nonzero (graceful degradation).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile

# Allow running both as `python scripts/validate.py` (portable sandbox) and via
# `uv run .../scripts/validate.py` (plugin) by adding this dir to sys.path.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _openscad import (  # noqa: E402
    OpenScadNotFound,
    emit_install_guidance,
    ensure_out_dir,
    find_openscad,
    run_openscad,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate (compile-check) an OpenSCAD model with --hardwarnings.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python scripts/validate.py --file examples/box.scad\n"
            "  python scripts/validate.py --file model.scad --out ./cad-output\n"
        ),
    )
    parser.add_argument("--file", required=True, help="Path to the .scad model to validate.")
    parser.add_argument(
        "--out",
        default="./cad-output",
        help="Output directory for the temporary CSG artifact (default: ./cad-output).",
    )
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    scad_file = os.path.abspath(args.file)
    if not os.path.isfile(scad_file):
        print(json.dumps({"ok": False, "error": "file_not_found", "file": scad_file}, indent=2))
        print(f"Model file not found: {scad_file}", file=sys.stderr)
        return 2

    # Resolve the binary up front so a missing install short-circuits cleanly.
    try:
        find_openscad()
    except OpenScadNotFound:
        return emit_install_guidance({"file": scad_file})

    out_dir = ensure_out_dir(args.out)

    # Compile to a temporary CSG file inside the output dir. CSG is fast and does
    # not require a full mesh tessellation, making it ideal for a syntax check.
    with tempfile.NamedTemporaryFile(
        suffix=".csg", dir=out_dir, delete=False
    ) as tmp:
        csg_path = tmp.name

    try:
        proc = run_openscad(["-o", csg_path, "--hardwarnings", scad_file])
    finally:
        # The CSG output is only a validation byproduct; remove it.
        if os.path.exists(csg_path):
            os.remove(csg_path)

    # OpenSCAD prints diagnostics to stderr. With --hardwarnings, a warning makes
    # the return code nonzero, so returncode is the authoritative success signal.
    stderr_lines = [ln for ln in proc.stderr.splitlines() if ln.strip()]
    warnings = [ln for ln in stderr_lines if "WARNING" in ln.upper()]
    errors = [ln for ln in stderr_lines if "ERROR" in ln.upper()]
    ok = proc.returncode == 0

    result = {
        "ok": ok,
        "file": scad_file,
        "returncode": proc.returncode,
        "warnings": warnings,
        "errors": errors,
        "diagnostics": stderr_lines,
    }
    print(json.dumps(result, indent=2))

    if ok:
        print("Validation passed (no errors, no hard warnings).", file=sys.stderr)
        return 0
    print("Validation FAILED. See errors/warnings above.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())

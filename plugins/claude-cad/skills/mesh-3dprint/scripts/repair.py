#!/usr/bin/env python3
"""Attempt to repair a mesh for 3D printing and export the result.

Repair steps (best-effort, order matters):
  1. Merge duplicate / coincident vertices.
  2. Remove degenerate faces (zero area) and duplicate faces.
  3. Remove unreferenced vertices.
  4. Fix face winding and recompute consistent outward normals.
  5. Fill holes where trimesh is able to.

Reports before/after stats and whether the result is watertight, then exports
to one or more formats (default STL). Units assumed to be millimetres.
"""

from __future__ import annotations

import argparse
import os
import sys

import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _mesh import (  # noqa: E402
    SUPPORTED_OUTPUT,
    basic_stats,
    die,
    dump_json,
    ensure_out,
    eprint,
    load_mesh,
)


def make_demo_mesh() -> trimesh.Trimesh:
    """A demo mesh with a deliberately removed face (a hole) to repair."""
    box = trimesh.creation.box(extents=(30.0, 30.0, 30.0))
    # Drop one face so the mesh is no longer watertight; repair should help.
    box.update_faces([i for i in range(len(box.faces)) if i != 0])
    box.remove_unreferenced_vertices()
    return box


def repair_mesh(mesh: trimesh.Trimesh) -> list[str]:
    """Mutate *mesh* in place; return a list of human-readable actions taken."""
    actions: list[str] = []

    v0, f0 = len(mesh.vertices), len(mesh.faces)

    # 1. Merge duplicate vertices (welds cracks between coincident verts).
    mesh.merge_vertices()
    if len(mesh.vertices) != v0:
        actions.append(f"merged duplicate vertices ({v0} -> {len(mesh.vertices)})")

    # 2. Remove degenerate (zero-area) and duplicate faces.
    try:
        mesh.update_faces(mesh.nondegenerate_faces())
        mesh.update_faces(mesh.unique_faces())
    except Exception as exc:  # noqa: BLE001
        eprint(f"  (face cleanup partial: {exc})")
    if len(mesh.faces) != f0:
        actions.append(f"removed degenerate/duplicate faces ({f0} -> {len(mesh.faces)})")

    # 3. Drop vertices no longer referenced by any face.
    mesh.remove_unreferenced_vertices()
    actions.append("removed unreferenced vertices")

    # 4. Fix winding + recompute consistent outward normals.
    try:
        trimesh.repair.fix_winding(mesh)
        trimesh.repair.fix_inversion(mesh)
        trimesh.repair.fix_normals(mesh)
        actions.append("fixed winding and normals")
    except Exception as exc:  # noqa: BLE001
        eprint(f"  (normal fix partial: {exc})")

    # 5. Fill holes where possible.
    if not mesh.is_watertight:
        try:
            filled = trimesh.repair.fill_holes(mesh)
            actions.append(
                "filled holes -> watertight" if filled
                else "attempted hole fill (still not watertight)"
            )
        except Exception as exc:  # noqa: BLE001
            eprint(f"  (hole fill partial: {exc})")

    # A final normal pass after filling helps consistency.
    try:
        trimesh.repair.fix_normals(mesh)
    except Exception:  # noqa: BLE001
        pass

    return actions


def export_mesh(mesh: trimesh.Trimesh, out_dir: str, base: str,
                formats: list[str]) -> list[str]:
    """Export *mesh* to each requested format; return absolute output paths."""
    paths: list[str] = []
    for fmt in formats:
        fmt = fmt.lower().strip()
        if fmt not in SUPPORTED_OUTPUT:
            die(f"unsupported export format '{fmt}'. "
                f"Choose from: {', '.join(SUPPORTED_OUTPUT)}")
        out_path = os.path.join(out_dir, f"{base}_repaired.{fmt}")
        try:
            mesh.export(out_path)
        except Exception as exc:  # noqa: BLE001
            die(f"failed exporting '{fmt}': {exc}")
        paths.append(os.path.abspath(out_path))
        eprint(f"Exported -> {out_path}")
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Repair a 3D mesh for printing and export it (units: mm).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python scripts/repair.py --file broken.stl --out ./cad-output\n"
            "  python scripts/repair.py --file part.obj --format stl,3mf\n"
            "  python scripts/repair.py --demo --out /tmp/mesh-smoke\n"
        ),
    )
    parser.add_argument("--file", help="Path to the input mesh.")
    parser.add_argument("--demo", action="store_true",
                        help="Repair a built-in demo mesh (a box missing a face).")
    parser.add_argument("--out", default="./cad-output",
                        help="Output directory (default: ./cad-output).")
    parser.add_argument("--format", default="stl",
                        help="Comma-separated export formats "
                             f"({', '.join(SUPPORTED_OUTPUT)}). Default: stl.")
    args = parser.parse_args()

    if not args.demo and not args.file:
        parser.error("provide --file <mesh> or --demo")

    out_dir = ensure_out(args.out)
    formats = [f for f in args.format.split(",") if f.strip()]

    if args.demo:
        eprint("Building demo mesh (box missing one face)...")
        mesh = make_demo_mesh()
        base = "demo"
    else:
        eprint(f"Loading {args.file} ...")
        mesh = load_mesh(args.file)
        base = os.path.splitext(os.path.basename(args.file))[0]

    before = basic_stats(mesh)
    eprint(f"Before: watertight={before['is_watertight']} "
           f"faces={before['n_faces']} verts={before['n_vertices']}")

    eprint("Repairing...")
    actions = repair_mesh(mesh)

    after = basic_stats(mesh)
    eprint(f"After:  watertight={after['is_watertight']} "
           f"faces={after['n_faces']} verts={after['n_vertices']}")

    paths = export_mesh(mesh, out_dir, base, formats)

    summary = {
        "source": "<demo>" if args.demo else os.path.abspath(args.file),
        "units": "mm",
        "actions": actions,
        "before": before,
        "after": after,
        "watertight_after_repair": after["is_watertight"],
        "fully_repaired": after["is_watertight"] and after["is_winding_consistent"],
        "output_files": paths,
    }
    dump_json(summary)


if __name__ == "__main__":
    main()

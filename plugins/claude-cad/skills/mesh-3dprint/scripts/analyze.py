#!/usr/bin/env python3
"""Printability analysis for a 3D mesh.

Loads a mesh (STL/3MF/OBJ/PLY/GLB), then reports the facts a slicer cares
about: watertightness, winding/normal consistency, volume, surface area,
bounding box, connected components, face/vertex counts, the Euler number, and
an *approximate* minimum wall-thickness estimate. Flagged issues come with a
severity and a suggested fix.

All measurements assume millimetres (the 3D-printing convention).
"""

from __future__ import annotations

import argparse
import os
import sys

import numpy as np
import trimesh

# Allow running both as "python scripts/analyze.py" and from elsewhere.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _mesh import (  # noqa: E402
    basic_stats,
    die,
    dump_json,
    ensure_out,
    eprint,
    load_mesh,
    _r,
)


def estimate_min_wall_thickness(mesh: trimesh.Trimesh, samples: int = 2000) -> "float | None":
    """Rough minimum wall-thickness estimate via inward ray casting.

    Method (clearly an *estimate*, not a metrology-grade measurement):
      1. Sample points on the surface together with their face normals.
      2. From each point, cast a ray *into* the solid (opposite the normal),
         starting just below the surface to avoid self-hits.
      3. The distance to the first hit on the opposite wall approximates the
         local thickness; the minimum across samples approximates the thinnest
         wall.

    Returns ``None`` if the estimate cannot be computed (e.g. no ray backend,
    or no rays hit an opposite wall).
    """
    try:
        n_faces = len(mesh.faces)
        count = min(samples, max(500, n_faces))
        points, face_idx = trimesh.sample.sample_surface(mesh, count)
        normals = mesh.face_normals[face_idx]

        # Nudge origins slightly inside the surface to dodge the originating face.
        eps = max(mesh.scale * 1e-4, 1e-4)
        origins = points - normals * eps
        directions = -normals  # shoot inward

        locations, ray_idx, _tri = mesh.ray.intersects_location(
            ray_origins=origins,
            ray_directions=directions,
            multiple_hits=False,
        )
        if len(locations) == 0:
            return None

        dists = np.linalg.norm(locations - origins[ray_idx], axis=1)
        # Discard near-zero artefacts from grazing/coincident hits.
        dists = dists[dists > eps * 2]
        if len(dists) == 0:
            return None
        return float(np.min(dists))
    except Exception as exc:  # noqa: BLE001
        eprint(f"  (wall-thickness estimate skipped: {exc})")
        return None


def build_issues(stats: dict, min_wall: "float | None", thin_threshold: float) -> list[dict]:
    """Translate raw stats into actionable, severity-tagged issues."""
    issues: list[dict] = []

    if not stats["is_watertight"]:
        issues.append({
            "id": "not_watertight",
            "severity": "high",
            "message": "Mesh is not watertight (has holes / open edges).",
            "fix": "Run repair.py to fill holes and merge vertices; a slicer "
                   "needs a closed solid to compute infill/shells.",
        })

    if not stats["is_winding_consistent"]:
        issues.append({
            "id": "inconsistent_winding",
            "severity": "high",
            "message": "Face winding/normals are inconsistent.",
            "fix": "Run repair.py to fix normals (trimesh.repair.fix_normals); "
                   "flipped normals cause inside-out shells.",
        })

    if stats["n_connected_components"] > 1:
        issues.append({
            "id": "multiple_components",
            "severity": "medium",
            "message": f"{stats['n_connected_components']} disconnected "
                       "components found.",
            "fix": "Confirm this is intentional (multi-part print). Stray shells "
                   "/ inner debris usually indicate a modelling error.",
        })

    if stats["volume_mm3"] is not None and stats["volume_mm3"] <= 0:
        issues.append({
            "id": "non_positive_volume",
            "severity": "high",
            "message": "Computed volume is non-positive.",
            "fix": "Normals are likely inverted; run repair.py to fix winding.",
        })

    if min_wall is not None and min_wall < thin_threshold:
        issues.append({
            "id": "thin_walls",
            "severity": "medium",
            "message": f"Estimated minimum wall thickness ~{min_wall:.3f} mm is "
                       f"below the {thin_threshold} mm guideline (FDM ~0.8 mm "
                       "for 2 perimeters at a 0.4 mm nozzle).",
            "fix": "Thicken thin walls, or use a smaller nozzle / line width. "
                   "Note this is an estimate; verify in your slicer.",
        })

    # A sane Euler number for a single closed genus-0 solid is 2.
    if stats["is_watertight"] and stats["n_connected_components"] == 1 \
            and stats["euler_number"] != 2:
        issues.append({
            "id": "unexpected_topology",
            "severity": "low",
            "message": f"Euler number is {stats['euler_number']} (expected 2 for "
                       "a simple closed solid); the model may have handles/holes "
                       "(genus > 0) or non-manifold features.",
            "fix": "Verify the topology is intentional; otherwise repair.",
        })

    return issues


def make_demo_mesh() -> trimesh.Trimesh:
    """A small but interesting demo solid: a box with a through-hole."""
    box = trimesh.creation.box(extents=(40.0, 30.0, 20.0))
    cyl = trimesh.creation.cylinder(radius=6.0, height=60.0)
    try:
        holed = box.difference(cyl)
        if isinstance(holed, trimesh.Trimesh) and len(holed.faces) > 0:
            return holed
    except Exception:  # noqa: BLE001 - manifold backend may be absent
        pass
    eprint("  (boolean backend unavailable; using a plain box for the demo)")
    return box


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Printability analysis for a 3D mesh (units: mm).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python scripts/analyze.py --file widget.stl --out ./cad-output\n"
            "  python scripts/analyze.py --demo --out /tmp/mesh-smoke\n"
            "  python scripts/analyze.py --file part.3mf --thin-threshold 1.0\n"
        ),
    )
    parser.add_argument("--file", help="Path to the input mesh "
                                       "(STL/3MF/OBJ/PLY/GLB).")
    parser.add_argument("--demo", action="store_true",
                        help="Use a built-in demo mesh instead of --file.")
    parser.add_argument("--out", default="./cad-output",
                        help="Output directory (default: ./cad-output).")
    parser.add_argument("--samples", type=int, default=2000,
                        help="Ray samples for the wall-thickness estimate "
                             "(default: 2000).")
    parser.add_argument("--thin-threshold", type=float, default=0.8,
                        help="Thin-wall warning threshold in mm (default: 0.8).")
    args = parser.parse_args()

    if not args.demo and not args.file:
        parser.error("provide --file <mesh> or --demo")

    out_dir = ensure_out(args.out)

    if args.demo:
        eprint("Building demo mesh (box with a through-hole)...")
        mesh = make_demo_mesh()
        source = "<demo>"
    else:
        eprint(f"Loading {args.file} ...")
        mesh = load_mesh(args.file)
        source = os.path.abspath(args.file)

    eprint("Computing geometric statistics...")
    stats = basic_stats(mesh)

    eprint("Estimating minimum wall thickness (ray sampling)...")
    min_wall = estimate_min_wall_thickness(mesh, samples=args.samples)

    issues = build_issues(stats, min_wall, args.thin_threshold)

    # Write a copy of the report next to other outputs for convenience.
    report = {
        "source": source,
        "units": "mm",
        "stats": stats,
        "min_wall_thickness_mm_estimate": _r(min_wall) if min_wall else None,
        "min_wall_thickness_note": (
            "Approximate: inward ray sampling from the surface. Verify in a "
            "slicer before trusting for tolerance-critical prints."
        ),
        "printable": len([i for i in issues if i["severity"] == "high"]) == 0,
        "issues": issues,
    }

    report_path = os.path.join(out_dir, "analysis_report.json")
    with open(report_path, "w") as fh:
        import json
        json.dump(report, fh, indent=2)
    report["report_file"] = os.path.abspath(report_path)

    eprint(f"Wrote report -> {report_path}")
    eprint(f"Issues found: {len(issues)} "
           f"(high: {sum(1 for i in issues if i['severity'] == 'high')})")

    dump_json(report)


if __name__ == "__main__":
    main()

"""Shared helpers for the mesh-3dprint skill.

These utilities load meshes consistently (always returning a single
``trimesh.Trimesh``) and provide small reporting helpers. Units are assumed
to be millimetres throughout (the de-facto convention for 3D printing).

The module is dependency-light on purpose: it only needs ``trimesh`` and
``numpy`` at import time. ``matplotlib`` / ``shapely`` are imported lazily by
the scripts that actually need them.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

import numpy as np
import trimesh


# Mesh formats we are happy to read/write. trimesh actually supports more, but
# these are the ones the skill advertises and exercises.
SUPPORTED_INPUT = (".stl", ".3mf", ".obj", ".ply", ".glb", ".gltf")
SUPPORTED_OUTPUT = ("stl", "3mf", "obj", "glb", "ply")


def eprint(*args: Any, **kwargs: Any) -> None:
    """Print human-readable progress to stderr (stdout is reserved for JSON)."""
    print(*args, file=sys.stderr, **kwargs)
    sys.stderr.flush()


def die(message: str, code: int = 1) -> "None":
    """Fail loudly with an actionable message and a nonzero exit code."""
    eprint(f"ERROR: {message}")
    sys.exit(code)


def ensure_out(out_dir: str) -> str:
    """Create the output directory if missing and return its absolute path."""
    abs_out = os.path.abspath(out_dir)
    os.makedirs(abs_out, exist_ok=True)
    return abs_out


def load_mesh(path: str) -> trimesh.Trimesh:
    """Load *path* and force a single :class:`trimesh.Trimesh`.

    trimesh may return a ``Scene`` (e.g. for GLB/OBJ with multiple objects).
    In that case we concatenate every geometry into one watertight-candidate
    mesh so the rest of the pipeline only ever deals with a single body.
    """
    abs_path = os.path.abspath(path)
    if not os.path.isfile(abs_path):
        die(f"input file not found: {abs_path}")

    ext = os.path.splitext(abs_path)[1].lower()
    if ext not in SUPPORTED_INPUT:
        eprint(
            f"WARNING: '{ext}' is not in the advertised input set "
            f"{SUPPORTED_INPUT}; attempting to load anyway."
        )

    try:
        loaded = trimesh.load(abs_path, force="mesh", process=False)
    except Exception as exc:  # noqa: BLE001 - surface any loader error clearly
        die(f"failed to load mesh '{abs_path}': {exc}")

    mesh = _coerce_to_trimesh(loaded)
    if mesh is None or len(mesh.faces) == 0:
        die(f"loaded mesh from '{abs_path}' has no faces (empty geometry?)")
    return mesh


def _coerce_to_trimesh(obj: Any) -> "trimesh.Trimesh | None":
    """Turn whatever trimesh.load returned into a single Trimesh."""
    if isinstance(obj, trimesh.Trimesh):
        return obj
    if isinstance(obj, trimesh.Scene):
        if len(obj.geometry) == 0:
            return None
        # Concatenate all child geometries into one mesh.
        meshes = [g for g in obj.dump() if isinstance(g, trimesh.Trimesh)]
        if not meshes:
            return None
        return trimesh.util.concatenate(meshes)
    # Some loaders hand back a list of geometries.
    if isinstance(obj, (list, tuple)):
        meshes = [g for g in obj if isinstance(g, trimesh.Trimesh)]
        if meshes:
            return trimesh.util.concatenate(meshes)
    return None


def basic_stats(mesh: trimesh.Trimesh) -> dict[str, Any]:
    """Collect the common geometric facts used by several scripts.

    Volume is only meaningful for watertight meshes; we still report it but
    flag whether it is trustworthy. Lengths are in millimetres, areas in mm^2,
    volumes in mm^3 (plus a cm^3 convenience field).
    """
    extents = mesh.extents if mesh.extents is not None else np.zeros(3)
    bbox = {
        "x_mm": _r(extents[0]),
        "y_mm": _r(extents[1]),
        "z_mm": _r(extents[2]),
    }

    watertight = bool(mesh.is_watertight)
    # mesh.volume can be negative / meaningless for open meshes.
    volume_mm3 = float(mesh.volume) if watertight else float("nan")

    try:
        components = mesh.split(only_watertight=False)
        n_components = len(components)
    except Exception:  # noqa: BLE001
        n_components = 1

    return {
        "is_watertight": watertight,
        "is_winding_consistent": bool(mesh.is_winding_consistent),
        "is_volume": bool(mesh.is_volume),
        "n_vertices": int(len(mesh.vertices)),
        "n_faces": int(len(mesh.faces)),
        "n_connected_components": int(n_components),
        "euler_number": int(mesh.euler_number),
        "surface_area_mm2": _r(float(mesh.area)),
        "volume_mm3": _r(volume_mm3) if watertight else None,
        "volume_cm3": _r(volume_mm3 / 1000.0) if watertight else None,
        "bounding_box_mm": bbox,
    }


def _r(value: float, ndigits: int = 4) -> "float | None":
    """Round a float for tidy JSON, passing through NaN/None as None."""
    if value is None:
        return None
    try:
        if np.isnan(value):
            return None
    except TypeError:
        return value
    return round(float(value), ndigits)


def dump_json(payload: dict[str, Any]) -> None:
    """Emit the final machine-readable summary to stdout."""
    print(json.dumps(payload, indent=2, default=_json_default))


def _json_default(obj: Any) -> Any:
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return str(obj)

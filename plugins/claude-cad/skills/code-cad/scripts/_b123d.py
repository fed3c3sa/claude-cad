"""Shared helpers for the code-cad skill (build123d / OpenCASCADE-OCP backend).

This module is imported by build.py, export.py, measure.py and snapshot.py.
It centralises three jobs:

  1. load_shape(script_path)  -> execute a user build123d script and dig out the
     resulting shape (a build123d Solid / Part / Compound / Shape, or a BuildPart
     context object).
  2. tessellate(shape)        -> (vertices, faces) numpy arrays for rendering /
     measuring, via a round-trip through STL (robust across build123d versions).
  3. ensure_out(path)         -> mkdir -p the output directory and return a Path.

Nothing here hardcodes absolute paths: everything is resolved from the arguments
passed in, so the scripts run identically under `uv run ... /abs/path/script.py`
(Claude Code / Desktop) and `python scripts/script.py` (portable sandbox).
"""

from __future__ import annotations

import os
import sys
import runpy
import tempfile
from pathlib import Path


# --------------------------------------------------------------------------- #
# Small utilities
# --------------------------------------------------------------------------- #
def ensure_out(path) -> Path:
    """Create the output directory if missing and return it as an absolute Path."""
    out = Path(path).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    return out


def log(msg: str) -> None:
    """Human-readable progress goes to stderr so stdout stays pure JSON."""
    print(msg, file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- #
# build123d import guard (gives an actionable message instead of a stack trace)
# --------------------------------------------------------------------------- #
def _require_build123d():
    try:
        import build123d  # noqa: F401
        return build123d
    except Exception as exc:  # pragma: no cover - exercised only when dep missing
        raise SystemExit(
            "ERROR: build123d is not installed in this Python environment.\n"
            "  build123d ships the OpenCASCADE (OCP) kernel and only has wheels for\n"
            "  Python 3.10-3.12 (NOT 3.13). Run with Python 3.12, e.g.:\n\n"
            "    uv run --python 3.12 --with build123d <script>.py ...\n"
            "  or:  pip install build123d   (inside a 3.12 venv)\n\n"
            f"  Underlying import error: {exc}"
        )


# --------------------------------------------------------------------------- #
# Shape extraction helpers
# --------------------------------------------------------------------------- #
def _unwrap_builder(candidate):
    """If `candidate` is a BuildPart/BuildSketch/BuildLine context, return its
    finished object (.part / .sketch / .line). Otherwise return it unchanged."""
    for attr in ("part", "sketch", "line"):
        if hasattr(candidate, attr):
            inner = getattr(candidate, attr)
            if inner is not None:
                return inner
    return candidate


def _is_shapeish(obj) -> bool:
    """True if `obj` looks like a build123d shape we can export/measure."""
    b3d = sys.modules.get("build123d")
    if b3d is None:
        return False
    # Names cover the common topology + builder result types across versions.
    type_names = (
        "Solid", "Part", "Compound", "Shape", "Shell", "Face",
        "Wire", "Edge", "Sketch", "Vertex",
    )
    candidates = tuple(
        getattr(b3d, name) for name in type_names if hasattr(b3d, name)
    )
    if candidates and isinstance(obj, candidates):
        return True
    # Builder contexts expose a non-None .part / .sketch / .line.
    return any(
        hasattr(obj, a) and getattr(obj, a) is not None
        for a in ("part", "sketch", "line")
    )


def load_shape(script_path):
    """Execute a user build123d script and return the resulting shape.

    The script is run in a namespace that already has ``from build123d import *``
    available, so users can write models without worrying about imports.

    Resolution order for the "answer" shape:
        1. a module-level variable named ``result``
        2. else ``part``
        3. else ``obj``
        4. else the last build123d shape created in the script

    Any of the above may be a BuildPart/BuildSketch/BuildLine context manager
    result, in which case its ``.part`` / ``.sketch`` / ``.line`` is unwrapped.
    """
    b3d = _require_build123d()

    script_path = Path(script_path).expanduser().resolve()
    if not script_path.is_file():
        raise SystemExit(f"ERROR: build123d script not found: {script_path}")

    # Seed the globals with the full build123d namespace so user scripts can use
    # Box, Cylinder, BuildPart, extrude, fillet, ... without importing anything.
    init_globals = {name: getattr(b3d, name) for name in dir(b3d)
                    if not name.startswith("_")}
    init_globals["__name__"] = "__b123d_user_model__"
    init_globals["__file__"] = str(script_path)

    # Run the script. runpy returns the resulting module namespace as a dict.
    # We chdir into the script's folder so relative paths inside the model resolve.
    prev_cwd = Path.cwd()
    prev_argv = list(sys.argv)
    try:
        os.chdir(script_path.parent)
        sys.argv = [str(script_path)]
        ns = runpy.run_path(str(script_path), init_globals=init_globals,
                            run_name="__b123d_user_model__")
    except SystemExit:
        raise
    except Exception as exc:
        raise SystemExit(
            f"ERROR: the build123d script raised while executing it:\n"
            f"  {script_path}\n  {type(exc).__name__}: {exc}"
        )
    finally:
        os.chdir(prev_cwd)
        sys.argv = prev_argv

    # 1-3: named variables, in priority order.
    for key in ("result", "part", "obj"):
        if key in ns and _is_shapeish(ns[key]):
            return _unwrap_builder(ns[key])

    # 4: fall back to the last shape-like value defined in the script.
    for value in reversed(list(ns.values())):
        if _is_shapeish(value):
            return _unwrap_builder(value)

    raise SystemExit(
        "ERROR: no build123d shape was found in the script.\n"
        f"  Script: {script_path}\n"
        "  Make the model's output discoverable by assigning it to a top-level\n"
        "  variable named `result` (preferred), `part`, or `obj`. For example:\n\n"
        "      with BuildPart() as bp:\n"
        "          Box(20, 20, 5)\n"
        "      result = bp.part\n\n"
        "  or simply:  result = Box(20, 20, 5)"
    )


def to_solid_compound(shape):
    """Best-effort coercion of a builder/shape into a single exportable shape.

    Returns the shape itself; callers that need a Compound can build one. Kept as
    a thin seam so future kernel-version quirks can be patched in one place.
    """
    return _unwrap_builder(shape)


# --------------------------------------------------------------------------- #
# Tessellation: robust STL round-trip -> (vertices, faces) numpy arrays
# --------------------------------------------------------------------------- #
def export_stl_temp(shape, tolerance: float = 0.1, angular_tolerance: float = 0.2) -> Path:
    """Export `shape` to a temporary binary STL and return its path.

    Used both by tessellate() and as a fallback STL exporter. We try the modern
    build123d ``export_stl`` first, then degrade gracefully to the OCP kernel.
    """
    b3d = _require_build123d()
    shape = _unwrap_builder(shape)

    tmp = Path(tempfile.gettempdir()) / f"_b123d_{os.getpid()}_{id(shape)}.stl"

    # Preferred: build123d's functional exporter (signature varies by version).
    export_stl = getattr(b3d, "export_stl", None)
    if export_stl is not None:
        try:
            export_stl(shape, str(tmp), tolerance=tolerance,
                       angular_tolerance=angular_tolerance)
            if tmp.is_file() and tmp.stat().st_size > 0:
                return tmp
        except TypeError:
            # Older/newer signatures may not accept the tolerance kwargs.
            export_stl(shape, str(tmp))
            if tmp.is_file() and tmp.stat().st_size > 0:
                return tmp
        except Exception:
            pass  # fall through to the Mesher / OCP paths

    # Fallback: the Mesher class (handles Compounds and assemblies too).
    Mesher = getattr(b3d, "Mesher", None)
    if Mesher is not None:
        try:
            m = Mesher()
            m.add_shape(shape)
            stl_like = tmp.with_suffix(".stl")
            m.write(str(stl_like))
            if stl_like.is_file() and stl_like.stat().st_size > 0:
                return stl_like
        except Exception:
            pass

    raise SystemExit(
        "ERROR: failed to tessellate / export the shape to STL.\n"
        "  The shape may be empty or invalid. Run build.py first to validate it."
    )


def tessellate(shape):
    """Return (vertices, faces) as numpy arrays for rendering / measuring.

    Strategy: export the shape to a temporary STL via build123d, then read it
    back with trimesh. This is version-robust and avoids touching low-level OCP
    tessellation APIs that change between releases.
    """
    try:
        import numpy as np
    except Exception as exc:  # pragma: no cover
        raise SystemExit(
            "ERROR: numpy is required for tessellation. Install it, e.g.:\n"
            "  uv run --python 3.12 --with build123d --with trimesh "
            "--with matplotlib --with numpy <script>.py ..."
        ) from exc

    try:
        import trimesh
    except Exception as exc:
        raise SystemExit(
            "ERROR: trimesh is required for tessellation / rendering. Install it:\n"
            "  uv run --python 3.12 --with build123d --with trimesh "
            "--with matplotlib --with numpy <script>.py ..."
        ) from exc

    stl_path = export_stl_temp(shape)
    try:
        mesh = trimesh.load(str(stl_path), force="mesh")
    finally:
        try:
            stl_path.unlink()
        except OSError:
            pass

    if mesh is None or len(getattr(mesh, "faces", [])) == 0:
        raise SystemExit(
            "ERROR: tessellation produced an empty mesh (no triangles).\n"
            "  Check that the model yields a non-empty solid."
        )

    vertices = np.asarray(mesh.vertices, dtype=float)
    faces = np.asarray(mesh.faces, dtype=int)
    return vertices, faces


# --------------------------------------------------------------------------- #
# Measurement helpers shared by measure.py / build.py
# --------------------------------------------------------------------------- #
def topology_counts(shape) -> dict:
    """Count solids / faces / edges / vertices on a build123d shape.

    Uses build123d's accessor methods (`.solids()`, `.faces()`, ...) which exist
    on Shape subclasses; missing accessors degrade to None rather than crashing.
    """
    shape = _unwrap_builder(shape)
    counts = {}
    for key, meth in (("solids", "solids"), ("faces", "faces"),
                      ("edges", "edges"), ("vertices", "vertices")):
        fn = getattr(shape, meth, None)
        try:
            counts[key] = len(fn()) if callable(fn) else None
        except Exception:
            counts[key] = None
    return counts


def bounding_box(shape) -> dict | None:
    """Return axis-aligned bounding box info in mm, or None if unavailable."""
    shape = _unwrap_builder(shape)
    bb_fn = getattr(shape, "bounding_box", None)
    if not callable(bb_fn):
        return None
    try:
        bb = bb_fn()
        mn, mx = bb.min, bb.max
        return {
            "min": [round(mn.X, 6), round(mn.Y, 6), round(mn.Z, 6)],
            "max": [round(mx.X, 6), round(mx.Y, 6), round(mx.Z, 6)],
            "size": [round(mx.X - mn.X, 6),
                     round(mx.Y - mn.Y, 6),
                     round(mx.Z - mn.Z, 6)],
        }
    except Exception:
        return None


def is_valid(shape):
    """Return the shape's validity flag if the kernel exposes one, else None."""
    shape = _unwrap_builder(shape)
    fn = getattr(shape, "is_valid", None)
    try:
        if callable(fn):
            return bool(fn())
        if fn is not None:
            return bool(fn)
    except Exception:
        return None
    return None

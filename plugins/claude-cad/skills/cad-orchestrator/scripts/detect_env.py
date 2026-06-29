#!/usr/bin/env python3
"""detect_env.py — probe the local CAD/3D/2D toolchain and report it as JSON.

This is the entry point for the claude-cad plugin's router skill. Run it first
whenever you are unsure what is installed on the current machine/surface, so you
can pick the right skill (code-cad / openscad-cad / svg-2d-drafting / dxf-cad /
mesh-3dprint) or fall back gracefully.

It is intentionally STDLIB-ONLY and must NEVER crash: every probe is wrapped so a
missing tool or module is simply reported as false/absent.

Examples
--------
  # Claude Code / Desktop (plugin installed):
  uv run --python 3.12 "${CLAUDE_PLUGIN_ROOT}/skills/cad-orchestrator/scripts/detect_env.py"

  # Portable / Cowork code-execution sandbox:
  python scripts/detect_env.py

  # Write the report to a file as well as stdout:
  python scripts/detect_env.py --out ./cad-output
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


# Python modules we care about for CAD/3D/2D work. (module name -> what it unlocks)
RELEVANT_MODULES = {
    "build123d": "parametric B-Rep solids; STEP/STL/3MF/GLB export (code-cad skill)",
    "cadquery": "alternative parametric B-Rep modeler (OCCT-based)",
    "ocp": "OpenCASCADE Python bindings (used by build123d/cadquery)",
    "ezdxf": "read/write DXF for laser/CNC/2D interchange (dxf-cad skill)",
    "trimesh": "mesh inspection/repair/printability + STL/3MF/GLB (mesh-3dprint skill)",
    "numpy": "numeric backbone for trimesh/build123d",
    "svgwrite": "programmatic SVG authoring (svg-2d-drafting skill)",
    "cairosvg": "rasterize SVG -> PNG previews",
    "matplotlib": "plot/preview 2D geometry and mesh sections",
    "shapely": "2D computational geometry (offsets, booleans for drafting/DXF)",
    "manifold3d": "fast, robust mesh booleans backend for trimesh",
}


def _safe_run(cmd: list[str]) -> str | None:
    """Run a command, returning trimmed stdout or None on any failure."""
    try:
        out = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        text = (out.stdout or out.stderr or "").strip()
        return text or None
    except Exception:  # noqa: BLE001 — never crash on a probe
        return None


def _which(binary: str) -> str | None:
    """Locate a binary on PATH, returning its absolute path or None."""
    return shutil.which(binary)


def probe_python() -> dict:
    """Report the interpreter actually running this script."""
    return {
        "version": platform.python_version(),
        "executable": sys.executable,
        "implementation": platform.python_implementation(),
    }


def probe_python312() -> dict:
    """Check for a Python 3.12 interpreter (needed for OCCT wheels).

    OCCT-based libs (build123d / cadquery via cadquery-ocp) currently ship
    wheels for 3.12 but NOT 3.13, so the plugin pins 3.12 for those skills.
    """
    candidates = ["python3.12", "python3.12.exe"]
    for cand in candidates:
        path = _which(cand)
        if path:
            ver = _safe_run([path, "--version"])
            return {"present": True, "path": path, "version": ver}
    # uv can also materialize a 3.12 on demand even if none is on PATH.
    return {"present": False, "path": None, "version": None}


def probe_uv() -> dict:
    """Detect uv (used to run scripts with auto-managed deps + a pinned Python)."""
    path = _which("uv")
    if not path:
        return {"present": False, "path": None, "version": None}
    ver = _safe_run([path, "--version"])
    return {"present": True, "path": path, "version": ver}


def probe_openscad() -> dict:
    """Detect the OpenSCAD CLI (needed by the openscad-cad skill to render/export)."""
    # Common binary names + a few well-known install locations on macOS/Windows.
    for cand in ("openscad", "openscad.com", "OpenSCAD"):
        path = _which(cand)
        if path:
            ver = _safe_run([path, "--version"])
            return {"present": True, "path": path, "version": ver}
    fallbacks = [
        "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD",
        "/Applications/OpenSCAD-Nightly.app/Contents/MacOS/OpenSCAD",
        r"C:\Program Files\OpenSCAD\openscad.exe",
        r"C:\Program Files\OpenSCAD (Nightly)\openscad.exe",
    ]
    for fb in fallbacks:
        if Path(fb).exists():
            ver = _safe_run([fb, "--version"])
            return {"present": True, "path": fb, "version": ver}
    return {"present": False, "path": None, "version": None}


def probe_modules() -> dict:
    """Try importing each relevant module; report importability + version."""
    results: dict[str, dict] = {}
    for mod, purpose in RELEVANT_MODULES.items():
        info: dict = {"importable": False, "version": None, "purpose": purpose}
        try:
            imported = __import__(mod)
            info["importable"] = True
            info["version"] = getattr(imported, "__version__", None)
        except Exception:  # noqa: BLE001 — missing/broken module is expected
            info["importable"] = False
        results[mod] = info
    return results


def build_recommendations(report: dict) -> list[str]:
    """Turn raw probe results into short, actionable routing hints."""
    recs: list[str] = []
    mods = report["modules"]

    def imp(name: str) -> bool:
        return bool(mods.get(name, {}).get("importable"))

    # --- 3D parametric (code-cad) ---
    if imp("build123d"):
        recs.append(
            "build123d importable: use the code-cad skill for parametric solids "
            "and STEP/STL/3MF/GLB export."
        )
    elif imp("cadquery"):
        recs.append(
            "cadquery importable (build123d absent): code-cad can fall back to "
            "CadQuery for B-Rep modeling."
        )
    else:
        py312 = report["python3_12"]["present"] or report["uv"]["present"]
        if py312:
            recs.append(
                "build123d not importable: run code-cad scripts via "
                "'uv run --python 3.12 --with build123d ...' (OCCT wheels need "
                "Python 3.12, not 3.13)."
            )
        else:
            recs.append(
                "build123d not importable and no Python 3.12/uv found: install uv "
                "(https://docs.astral.sh/uv/) or 'brew install python@3.12', then "
                "use code-cad with --python 3.12."
            )

    # --- OpenSCAD ---
    if report["openscad"]["present"]:
        recs.append("openscad present: openscad-cad skill can render/export directly.")
    else:
        hint = "openscad missing: install it (macOS: 'brew install --cask openscad'; "
        hint += "Linux: 'sudo apt install openscad'; Windows: download from openscad.org). "
        hint += "Until then prefer code-cad (build123d) for parametric solids."
        recs.append(hint)

    # --- DXF / 2D interchange ---
    if imp("ezdxf"):
        recs.append("ezdxf importable: use dxf-cad for DXF (laser/CNC/2D interchange).")
    else:
        recs.append(
            "ezdxf not importable: run dxf-cad via 'uv run --with ezdxf ...' "
            "(pure-Python, no system deps; works on 3.13 too)."
        )

    # --- Mesh / 3D-print prep ---
    if imp("trimesh"):
        booleans = "with manifold3d backend" if imp("manifold3d") else "(add manifold3d for robust booleans)"
        recs.append(f"trimesh importable {booleans}: use mesh-3dprint for repair/printability/slicing prep.")
    else:
        recs.append(
            "trimesh not importable: run mesh-3dprint via "
            "'uv run --with trimesh,numpy,manifold3d ...' (pure-Python)."
        )

    # --- 2D drafting (SVG) ---
    if imp("svgwrite") or imp("matplotlib"):
        png = "with PNG preview" if imp("cairosvg") else "(add cairosvg for PNG previews)"
        recs.append(f"SVG drafting stack present {png}: use svg-2d-drafting for dimensioned 2D drawings.")
    else:
        recs.append(
            "SVG stack absent: run svg-2d-drafting via "
            "'uv run --with svgwrite,cairosvg ...' (pure-Python)."
        )

    # --- Format guidance (always useful) ---
    recs.append(
        "Default export by goal -> STEP (engineering/interchange), STL or 3MF "
        "(3D printing), DXF/SVG (2D/laser/CNC), GLB (web/preview)."
    )
    return recs


def build_report() -> dict:
    """Assemble the full environment report (never raises)."""
    report: dict = {
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
        },
        "python": probe_python(),
        "python3_12": probe_python312(),
        "uv": probe_uv(),
        "openscad": probe_openscad(),
        "modules": probe_modules(),
    }
    report["recommendations"] = build_recommendations(report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="detect_env.py",
        description=(
            "Probe the local CAD/3D/2D toolchain (Python, python3.12, uv, openscad, "
            "and CAD Python modules) and print a JSON report with routing "
            "recommendations. Stdlib-only; never crashes on missing tools."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  uv run --python 3.12 \"${CLAUDE_PLUGIN_ROOT}/skills/cad-orchestrator/"
            "scripts/detect_env.py\"\n"
            "  python scripts/detect_env.py\n"
            "  python scripts/detect_env.py --out ./cad-output\n"
        ),
    )
    parser.add_argument(
        "--out",
        default="./cad-output",
        help="Directory to also write env-report.json into (default: ./cad-output).",
    )
    parser.add_argument(
        "--no-file",
        action="store_true",
        help="Print only to stdout; do not write env-report.json.",
    )
    args = parser.parse_args()

    print("[detect_env] probing CAD toolchain...", file=sys.stderr)
    report = build_report()

    produced: list[str] = []
    if not args.no_file:
        try:
            out_dir = Path(args.out).expanduser().resolve()
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / "env-report.json"
            out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
            produced.append(str(out_path))
            print(f"[detect_env] wrote report -> {out_path}", file=sys.stderr)
        except Exception as exc:  # noqa: BLE001 — file write is best-effort
            print(f"[detect_env] WARNING: could not write report file: {exc}", file=sys.stderr)

    # Human-readable progress to stderr; machine-readable JSON to stdout.
    importable = sorted(m for m, v in report["modules"].items() if v["importable"])
    print(
        "[detect_env] python={ver} python3.12={p312} uv={uv} openscad={oscad} "
        "modules=[{mods}]".format(
            ver=report["python"]["version"],
            p312=report["python3_12"]["present"],
            uv=report["uv"]["present"],
            oscad=report["openscad"]["present"],
            mods=", ".join(importable) or "none",
        ),
        file=sys.stderr,
    )

    # The summary object printed to stdout carries produced files + key facts.
    summary = dict(report)
    summary["produced_files"] = produced
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

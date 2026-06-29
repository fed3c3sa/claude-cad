#!/usr/bin/env python3
"""route.py — map a free-text CAD goal to the right claude-cad skill/MCP + command.

This is a deterministic, stdlib-only helper for the router skill. Given a short
description of what the user wants (and, optionally, the env report from
detect_env.py), it prints a JSON routing decision: which skill or MCP to use, the
recommended export format, the exact command template, and any fallbacks. It does
NOT do any CAD work itself — it just decides where to send the request.

Examples
--------
  python scripts/route.py --goal "design a parametric bracket and export STEP"
  python scripts/route.py --goal "fix my STL, is it printable?" --env ./cad-output/env-report.json
  python scripts/route.py --goal "floor plan with dimensions" --surface cowork
  python scripts/route.py --demo
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


# Ordered rules: the FIRST rule whose pattern matches the goal wins.
# Each rule carries the routing target, default export format, command template,
# and a short rationale. {ROOT} is a placeholder for ${CLAUDE_PLUGIN_ROOT}.
ROUTING_RULES = [
    {
        "id": "mesh-3dprint",
        "pattern": r"\b(stl|3mf|mesh|printab\w*|slic\w*|repair|watertight|manifold|"
                   r"non-manifold|3d print\w*|3d-print\w*|supports?|overhang)\b",
        "skill": "mesh-3dprint",
        "mcp": None,
        "format": "STL/3MF",
        "command": 'uv run --python 3.12 --with trimesh,numpy,manifold3d '
                   '"{ROOT}/skills/mesh-3dprint/scripts/<script>.py" --in <mesh> --out ./cad-output',
        "why": "Mesh inspection/repair/printability/slicing-prep work -> trimesh-based mesh-3dprint.",
    },
    {
        "id": "dxf-cad",
        "pattern": r"\b(dxf|laser\s*cut\w*|laser-cut\w*|cnc|router|gcode profile|"
                   r"cut\s*profile|2d profile|plasma)\b",
        "skill": "dxf-cad",
        "mcp": None,
        "format": "DXF",
        "command": 'uv run --with ezdxf,shapely '
                   '"{ROOT}/skills/dxf-cad/scripts/<script>.py" --out ./cad-output',
        "why": "DXF interchange / laser-cut / CNC profile -> ezdxf-based dxf-cad (pure-Python).",
    },
    {
        "id": "svg-2d-drafting",
        "pattern": r"\b(svg|2d drawing|technical drawing|dimension\w*|floor\s*plan|"
                   r"schematic|blueprint|drafting|drawing sheet|title block|elevation)\b",
        "skill": "svg-2d-drafting",
        "mcp": None,
        "format": "SVG (+ PNG preview)",
        "command": 'uv run --with svgwrite,cairosvg '
                   '"{ROOT}/skills/svg-2d-drafting/scripts/<script>.py" --out ./cad-output',
        "why": "2D dimensioned drawing / floor plan / schematic layout -> svg-2d-drafting.",
    },
    {
        "id": "openscad-cad",
        "pattern": r"\b(openscad|\.scad\b|scad\b|module\s*\(|customizer)\b",
        "skill": "openscad-cad",
        "mcp": None,
        "format": "STL (+ PNG previews)",
        "command": 'uv run "{ROOT}/skills/openscad-cad/scripts/<script>.py" '
                   '--in model.scad --out ./cad-output  '
                   '# requires the openscad binary (brew install --cask openscad)',
        "why": "OpenSCAD-style script-based solid -> openscad-cad (needs the openscad binary).",
    },
    {
        "id": "code-cad",
        "pattern": r"\b(step\b|stp\b|parametric|cad\b|solid\b|3d model\w*|design a|"
                   r"model a|bracket|gear|flange|enclosure|bolt|nut|screw|mechanical\s*part|"
                   r"fillet|chamfer|extrude|revolve|loft|b-?rep|brep)\b",
        "skill": "code-cad",
        "mcp": "build123d",
        "format": "STEP (engineering) / STL or 3MF (printing) / GLB (preview)",
        "command": 'uv run --python 3.12 --with build123d '
                   '"{ROOT}/skills/code-cad/scripts/<script>.py" --out ./cad-output',
        "why": "Parametric 3D solid / mechanical part / 'design a ...' -> code-cad (build123d). "
               "On Claude Code/Desktop the build123d MCP can drive an iterative model/measure/render loop.",
    },
]

# Topics we don't solve with the bundled pure-code skills; suggest opt-in setup.
SUGGEST_RULES = [
    {
        "id": "organic-render",
        "pattern": r"\b(blender|render\w*|organic|sculpt\w*|artistic|texture\w*|"
                   r"material\w*|scene|asset library|polyhaven|sketchfab|animation)\b",
        "suggest": "Blender (optional MCP)",
        "how": "Run /claude-cad:cad-setup to enable the Blender MCP "
               "(local Blender app + BlenderMCP add-on required).",
        "format": "GLB/OBJ/STL",
        "why": "Organic / artistic / rendering / asset-library / scene work -> Blender, not the code skills.",
    },
    {
        "id": "feature-tree-fem",
        "pattern": r"\b(freecad|feature\s*tree|feature-tree|partdesign|fem\b|finite element|"
                   r"calculix|simulation|structural analysis|stress analysis)\b",
        "suggest": "FreeCAD (optional MCP)",
        "how": "Run /claude-cad:cad-setup to enable the FreeCAD MCP "
               "(local FreeCAD 1.0/1.1 + the FreeCADMCP addon required).",
        "format": "STEP/STL",
        "why": "True feature-tree CAD or FEM -> FreeCAD, not the code skills.",
    },
    {
        "id": "text-to-3d-cloud",
        "pattern": r"\b(text[\s-]*to[\s-]*3d|text2cad|text-to-cad|generate a 3d model from text|"
                   r"meshy|hyper3d|rodin|\bzoo\b|kcl|no local app|cloud cad)\b",
        "suggest": "Cloud generators (Zoo / Meshy / Hyper3D — opt-in, need API keys)",
        "how": "Run /claude-cad:cad-setup to wire a cloud generator; set the relevant API key "
               "(ZOO_API_TOKEN / MESHY_API_KEY / HYPER3D_API_KEY).",
        "format": "STEP/GLTF (Zoo) or GLB/FBX/OBJ (Meshy/Hyper3D)",
        "why": "Text-to-3D / cloud B-Rep with no local app -> Zoo/Meshy/Hyper3D (cloud, opt-in).",
    },
]


def load_env(env_path: str | None) -> dict | None:
    """Load a detect_env.py report if provided; tolerate a missing/bad file."""
    if not env_path:
        return None
    try:
        return json.loads(Path(env_path).expanduser().read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"[route] WARNING: could not read env report '{env_path}': {exc}", file=sys.stderr)
        return None


def surface_note(surface: str) -> str:
    """Return a per-surface note about MCP vs. pure-code execution."""
    s = (surface or "auto").lower()
    if s in ("cowork", "web", "claude.ai", "code-execution"):
        return ("Surface=cowork/web: NO local MCP runs here. Use the pure-code skill scripts "
                "via Code Execution (pip install <deps> && python scripts/<script>.py).")
    if s in ("code", "claude-code", "desktop", "claude-desktop"):
        return ("Surface=Claude Code/Desktop: the build123d MCP may be available for an "
                "iterative model/measure/render loop; otherwise use the pure-code scripts via uv.")
    return ("Surface=auto: if a relevant MCP (e.g. build123d) is connected use it for an "
            "iterative loop; otherwise run the pure-code scripts (uv on Code/Desktop, pip on Cowork).")


def decide(goal: str, env: dict | None, surface: str) -> dict:
    """Produce a routing decision for the given goal."""
    g = goal.lower().strip()
    decision: dict = {
        "goal": goal,
        "surface_note": surface_note(surface),
        "primary": None,
        "suggestions": [],
        "fallbacks": [],
        "env_used": bool(env),
    }

    # 1) Primary route: first matching hard rule.
    for rule in ROUTING_RULES:
        if re.search(rule["pattern"], g):
            decision["primary"] = {
                "skill": rule["skill"],
                "mcp": rule["mcp"],
                "recommended_format": rule["format"],
                "command_template": rule["command"].replace("{ROOT}", "${CLAUDE_PLUGIN_ROOT}"),
                "why": rule["why"],
            }
            break

    # 2) Opt-in suggestions (additive — can fire alongside a primary route).
    for rule in SUGGEST_RULES:
        if re.search(rule["pattern"], g):
            decision["suggestions"].append({
                "enable": rule["suggest"],
                "how": rule["how"],
                "recommended_format": rule["format"],
                "why": rule["why"],
            })

    # 3) If nothing matched at all, default to code-cad and say so.
    if decision["primary"] is None and not decision["suggestions"]:
        decision["primary"] = {
            "skill": "code-cad",
            "mcp": "build123d",
            "recommended_format": "STEP (engineering) / STL or 3MF (printing)",
            "command_template": 'uv run --python 3.12 --with build123d '
                                '"${CLAUDE_PLUGIN_ROOT}/skills/code-cad/scripts/<script>.py" --out ./cad-output',
            "why": "No specific signal detected; defaulting to parametric code-cad. "
                   "Run detect_env.py and re-route if the goal is really 2D/DXF/mesh.",
        }

    # 4) Environment-aware fallbacks: warn when the chosen tool isn't available.
    if env:
        mods = {k: v.get("importable") for k, v in env.get("modules", {}).items()}
        oscad = env.get("openscad", {}).get("present")
        prim = decision["primary"]
        if prim:
            if prim["skill"] == "code-cad" and not mods.get("build123d"):
                decision["fallbacks"].append(
                    "build123d not importable in this env: invoke code-cad via "
                    "'uv run --python 3.12 --with build123d ...' (OCCT wheels need 3.12)."
                )
            if prim["skill"] == "openscad-cad" and not oscad:
                decision["fallbacks"].append(
                    "openscad binary missing: install it (brew install --cask openscad) "
                    "or switch to code-cad for a parametric solid instead."
                )
            if prim["skill"] == "dxf-cad" and not mods.get("ezdxf"):
                decision["fallbacks"].append(
                    "ezdxf not importable: invoke dxf-cad via 'uv run --with ezdxf ...'."
                )
            if prim["skill"] == "mesh-3dprint" and not mods.get("trimesh"):
                decision["fallbacks"].append(
                    "trimesh not importable: invoke mesh-3dprint via "
                    "'uv run --with trimesh,numpy,manifold3d ...'."
                )
            if prim["skill"] == "svg-2d-drafting" and not (mods.get("svgwrite") or mods.get("matplotlib")):
                decision["fallbacks"].append(
                    "SVG stack not importable: invoke svg-2d-drafting via "
                    "'uv run --with svgwrite,cairosvg ...'."
                )

    return decision


def demo_goals() -> list[str]:
    return [
        "design a parametric mounting bracket and export STEP",
        "fix my STL and tell me if it is printable",
        "make a laser-cut DXF profile for a gear",
        "draw a dimensioned floor plan as SVG",
        "render an organic dragon sculpture in Blender",
        "text-to-3d a toy car with no local app",
    ]


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="route.py",
        description=(
            "Map a free-text CAD goal to the right claude-cad skill/MCP, recommended "
            "export format, and exact command template. Deterministic and stdlib-only."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            '  python scripts/route.py --goal "design a bracket and export STEP"\n'
            '  python scripts/route.py --goal "fix my STL" --env ./cad-output/env-report.json\n'
            '  python scripts/route.py --goal "floor plan with dimensions" --surface cowork\n'
            "  python scripts/route.py --demo\n"
        ),
    )
    parser.add_argument("--goal", help="Free-text description of what the user wants to make.")
    parser.add_argument(
        "--env",
        help="Optional path to a detect_env.py report (env-report.json) for availability-aware fallbacks.",
    )
    parser.add_argument(
        "--surface",
        default="auto",
        help="Execution surface: auto | code | desktop | cowork (default: auto).",
    )
    parser.add_argument(
        "--out",
        default="./cad-output",
        help="Directory to write routing.json into (default: ./cad-output).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Route a built-in set of example goals (for testing the router).",
    )
    args = parser.parse_args()

    if not args.goal and not args.demo:
        parser.error("provide --goal \"...\" or use --demo")

    env = load_env(args.env)
    print(f"[route] surface={args.surface} env={'loaded' if env else 'none'}", file=sys.stderr)

    if args.demo:
        decisions = [decide(g, env, args.surface) for g in demo_goals()]
        result: dict = {"mode": "demo", "decisions": decisions}
    else:
        result = decide(args.goal, env, args.surface)

    # Persist the decision so the orchestrator (or a human) can inspect it later.
    produced: list[str] = []
    try:
        out_dir = Path(args.out).expanduser().resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "routing.json"
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        produced.append(str(out_path))
        print(f"[route] wrote decision -> {out_path}", file=sys.stderr)
    except Exception as exc:  # noqa: BLE001 — file write is best-effort
        print(f"[route] WARNING: could not write routing.json: {exc}", file=sys.stderr)

    out = dict(result) if isinstance(result, dict) else {"result": result}
    out["produced_files"] = produced
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

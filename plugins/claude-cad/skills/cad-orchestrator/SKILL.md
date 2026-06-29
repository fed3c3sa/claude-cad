---
name: cad-orchestrator
description: Router and entry point for the claude-cad toolkit. Use this FIRST whenever the user wants to do anything CAD/3D/2D — "design a part", parametric solid, mechanical component, 3D model, STEP/STL/3MF/GLB export, OpenSCAD script, 2D technical/dimensioned drawing, floor plan, schematic, DXF for laser-cut/CNC, mesh repair, "is this printable", slicing prep, or organic/render/text-to-3D work. It detects the local toolchain (build123d, OpenSCAD, ezdxf, trimesh, SVG, MCPs) and routes the request to the correct skill (code-cad, openscad-cad, svg-2d-drafting, dxf-cad, mesh-3dprint) or recommends enabling an optional MCP (Blender, FreeCAD) or cloud generator (Zoo/Meshy/Hyper3D).
---

Routing brain for the claude-cad plugin: it figures out *what* the user wants, *what's available* on this machine/surface, and *which* skill or MCP should handle it.

## When to use
- ANY CAD / 3D / 2D request, especially at the start, before picking a tool.
- When you're unsure what's installed (build123d? openscad? trimesh?) or which surface you're on (Claude Code/Desktop vs. Cowork/web).
- When a request spans formats (e.g. "design a bracket, then make it printable, then a DXF") and you need to chain skills.

## When NOT to use
- Once routing is decided and the right skill is already running, work in that skill directly — don't re-route every step.
- For non-CAD tasks (this skill only dispatches CAD/3D/2D work).

## How to use
Two scripts, both stdlib-only (no third-party deps).

1) **Detect the environment first** (do this whenever unsure what's available):

Claude Code / Desktop (plugin installed):
```
uv run --python 3.12 "${CLAUDE_PLUGIN_ROOT}/skills/cad-orchestrator/scripts/detect_env.py" --out ./cad-output
```
Portable / Cowork code-execution sandbox (files uploaded as a skill zip):
```
python scripts/detect_env.py --out ./cad-output
```
It prints a JSON report (python version, python3.12 present?, uv, openscad, importable modules) plus a `recommendations` list. It never crashes — missing tools are just reported `false`.

2) **Route a goal** to the right skill (optionally feeding it the env report for availability-aware fallbacks):

Claude Code / Desktop:
```
uv run --python 3.12 "${CLAUDE_PLUGIN_ROOT}/skills/cad-orchestrator/scripts/route.py" \
  --goal "design a parametric bracket and export STEP" \
  --env ./cad-output/env-report.json --surface code --out ./cad-output
```
Portable / Cowork:
```
python scripts/route.py --goal "fix my STL, is it printable?" --surface cowork --out ./cad-output
```
`route.py` returns the chosen `skill`/`mcp`, the recommended export format, an exact `command_template`, a `why`, and any `fallbacks`. Use `--demo` to see example routings.

### Routing cheat-sheet (what each goal maps to)
- Parametric 3D solid / mechanical part / "design a ..." / STEP → **code-cad** (build123d). On Claude Code/Desktop the **build123d MCP** (tools prefixed `build123d`) may be connected for an iterative model → measure → render loop.
- OpenSCAD-style script (`.scad`, `module()`, customizer) → **openscad-cad** (needs the `openscad` binary).
- 2D technical/dimensioned drawing, floor plan, schematic layout → **svg-2d-drafting** (SVG, optional PNG).
- DXF interchange, laser-cut, CNC/router profile → **dxf-cad** (ezdxf; pure-Python).
- Mesh repair, "is this printable", fix STL, slicing prep → **mesh-3dprint** (trimesh).
- Organic / artistic / render / asset libraries / scene → suggest enabling **Blender** via `/claude-cad:cad-setup` (optional MCP).
- True feature-tree CAD / FEM → suggest **FreeCAD** via `/claude-cad:cad-setup`.
- Text-to-3D / cloud B-Rep with no local app → suggest **Zoo / Meshy / Hyper3D** (cloud, opt-in, API keys).

### Surface awareness (important)
- **Claude Code / Desktop**: MCPs can run. If a relevant MCP is connected (e.g. `build123d`), prefer it for an iterative loop; otherwise run the pure-code skill scripts via `uv`.
- **Cowork / web (Code Execution)**: NO local MCP runs. Always use the pure-code skill scripts (`pip install <deps> && python scripts/<script>.py`).
- If a needed system tool/MCP is absent (e.g. `openscad` not installed), fall back to the pure-code skills and say so explicitly. `detect_env.py` + `route.py --env ...` will surface these fallbacks for you.

### Default export format by goal
- **STEP** → engineering / interchange / hand-off to other CAD.
- **STL** or **3MF** → 3D printing (3MF preferred when you need units/color/multi-object).
- **DXF / SVG** → 2D, laser, CNC.
- **GLB** → web / quick preview / sharing.

## Outputs
- `./cad-output/env-report.json` — the toolchain probe (from `detect_env.py`).
- `./cad-output/routing.json` — the routing decision (from `route.py`).
Both scripts also print the same JSON to stdout and human-readable progress to stderr. This skill produces **no CAD geometry itself** — it only decides which downstream skill/MCP does.

## Tips / gotchas
- OCCT-based libs (build123d / cadquery) ship wheels for **Python 3.12, not 3.13** — always run code-cad with `uv run --python 3.12 ...`. `dxf-cad`, `mesh-3dprint`, and `svg-2d-drafting` are pure-Python and run on 3.13 too.
- `openscad` is a separate native app; if missing, `detect_env.py` tells you how to install it and `route.py` falls back to code-cad.
- Optional MCPs and cloud generators are opt-in and may execute code with no sandbox — enable them only in trusted local sessions via `/claude-cad:cad-setup`.
- Run `detect_env.py` once per session; reuse `./cad-output/env-report.json` for subsequent `route.py` calls.

See **reference.md** for the full capability matrix (goal → skill/MCP → command → format), the three-layer model, and the per-surface availability table.

# cad-orchestrator — reference

Deep reference for routing CAD/3D/2D work across the claude-cad toolkit. The
`SKILL.md` body is the quick version; this file is the full map.

---

## 1. The three-layer model

claude-cad is organized in three layers. Always prefer the lowest layer that can
do the job, because lower layers are more portable and need no setup.

1. **Pure-code skills (always available, bundled in the plugin).**
   Headless Python scripts run via `uv` (Claude Code/Desktop) or `pip + python`
   (Cowork/web). No GUI app, no MCP, no network. These are the default and the
   universal fallback.
   - `code-cad` (build123d) · `openscad-cad` (needs the `openscad` binary) ·
     `svg-2d-drafting` · `dxf-cad` · `mesh-3dprint`.

2. **Optional local MCP servers (opt-in, Claude Code/Desktop only).**
   Drive a running desktop app for an interactive model → inspect → render loop.
   Enabled via `/claude-cad:cad-setup`. Several can execute arbitrary code in the
   host app with NO sandbox — enable only in trusted local sessions.
   - `build123d` MCP (the only one wired by default, in `.mcp.json`) ·
     `blender` · `freecad` · `rhino` · `3dsmax` (Windows) · `unity`.

3. **Cloud generators (opt-in, need API keys).**
   No local app; good for text/image-to-3D and hosted B-Rep. Enabled via
   `/claude-cad:cad-setup`; set the relevant key.
   - `zoo` (`ZOO_API_TOKEN`, text-to-CAD → STEP/GLTF) ·
     `meshy` (`MESHY_API_KEY`, text/image-to-3D → GLB/FBX/OBJ) ·
     `hyper3d` / Rodin (`HYPER3D_API_KEY`, text/image-to-3D).
   - Commercial connectors (vendor APIs, follow vendor docs): Fusion 360,
     Onshape, AutoCAD.

---

## 2. Capability matrix — goal → skill/MCP → command → output

| Goal | Layer | Skill / MCP | Command template | Output format |
|---|---|---|---|---|
| Parametric 3D solid, mechanical part, "design a ..." | 1 (or MCP) | `code-cad` (build123d); `build123d` MCP if connected | `uv run --python 3.12 --with build123d "${CLAUDE_PLUGIN_ROOT}/skills/code-cad/scripts/<script>.py" --out ./cad-output` | **STEP** (eng) / **STL**·**3MF** (print) / **GLB** (preview) |
| Engineering interchange / hand-off | 1 | `code-cad` | as above, export STEP | **STEP** |
| OpenSCAD-style script (`.scad`, `module()`, customizer) | 1 | `openscad-cad` | `uv run "${CLAUDE_PLUGIN_ROOT}/skills/openscad-cad/scripts/<script>.py" --in model.scad --out ./cad-output` *(needs `openscad`)* | **STL** + PNG previews |
| 2D technical / dimensioned drawing, floor plan, schematic | 1 | `svg-2d-drafting` | `uv run --with svgwrite,cairosvg "${CLAUDE_PLUGIN_ROOT}/skills/svg-2d-drafting/scripts/<script>.py" --out ./cad-output` | **SVG** (+ PNG) |
| DXF interchange, laser-cut, CNC/router profile | 1 | `dxf-cad` | `uv run --with ezdxf,shapely "${CLAUDE_PLUGIN_ROOT}/skills/dxf-cad/scripts/<script>.py" --out ./cad-output` | **DXF** |
| Mesh repair, "is this printable", fix STL, slicing prep | 1 | `mesh-3dprint` | `uv run --python 3.12 --with trimesh,numpy,manifold3d "${CLAUDE_PLUGIN_ROOT}/skills/mesh-3dprint/scripts/<script>.py" --in <mesh> --out ./cad-output` | **STL** / **3MF** |
| Organic / artistic / sculpt / render / scene / asset libs | 2 | `blender` MCP | enable via `/claude-cad:cad-setup` | GLB / OBJ / STL |
| True feature-tree CAD (PartDesign) / FEM analysis | 2 | `freecad` MCP | enable via `/claude-cad:cad-setup` | STEP / STL |
| NURBS / Grasshopper algorithmic modeling | 2 | `rhino` MCP | enable via `/claude-cad:cad-setup` | per app |
| Text-to-3D / cloud B-Rep, no local app | 3 | `zoo` / `meshy` / `hyper3d` | enable via `/claude-cad:cad-setup` + API key | STEP/GLTF (Zoo); GLB/FBX/OBJ (Meshy/Hyper3D) |

> When a cloud or MCP path produces a mesh, route it back through **mesh-3dprint**
> for repair + a printability check before slicing.

---

## 3. Per-surface availability

| Capability | Claude Code | Claude Desktop | Cowork / web (Code Execution) |
|---|---|---|---|
| Pure-code skills (layer 1) via `uv` | yes | yes | no `uv` → use `pip install ... && python scripts/...` |
| `build123d` MCP (default) | if connected | if connected | **no** (no MCP runs) |
| Optional local MCPs (Blender/FreeCAD/…) | opt-in, local app | opt-in, local app | **no** |
| Cloud generators (Zoo/Meshy/Hyper3D) | opt-in + key | opt-in + key | only if exposed as a remote HTTPS connector |
| `openscad` binary | if installed | if installed | only if present in the sandbox image |

**Rule of thumb:**
- On **Code/Desktop**: prefer a connected MCP for an iterative loop; else run the
  pure-code scripts with `uv` (pin `--python 3.12` for build123d/mesh).
- On **Cowork/web**: there is no MCP and no `uv` — always use the pure-code skill
  scripts via Code Execution (`pip install <deps> && python scripts/<script>.py`).
- If the chosen tool is missing, fall back to a layer-1 skill and tell the user
  what to install (`detect_env.py` + `route.py --env ...` surface this).

---

## 4. Format decision guide

| You want… | Use | Why |
|---|---|---|
| Hand-off to other CAD, dimensionally exact B-Rep | **STEP** | Lossless solid interchange; the engineering default. |
| 3D printing, single color/material | **STL** | Universal slicer input; mesh only, no units metadata. |
| 3D printing with units, color, multi-object | **3MF** | Modern, carries units/color/assembly; preferred over STL when available. |
| Web view, quick share, AR/preview | **GLB** | Compact, textured, glTF binary; not for manufacturing. |
| 2D laser / CNC / plotter, vector interchange | **DXF** | The 2D interchange workhorse. |
| 2D drawing/diagram to view or print | **SVG** | Crisp vector, easy to rasterize to PNG. |

---

## 5. Decision flow (pseudo)

```
1. detect_env.py            # what's installed + which surface
2. route.py --goal "<...>" --env env-report.json --surface <code|desktop|cowork>
3. Read route's "primary" (skill/mcp + command_template + format) and "fallbacks".
4. If a suggestion fired (Blender/FreeCAD/cloud), offer /claude-cad:cad-setup.
5. Hand off to the chosen skill; chain skills as needed
   (e.g. code-cad → mesh-3dprint → dxf-cad).
6. Stop re-routing once inside the target skill.
```

---

## 6. Common multi-skill chains

- **Design → print**: `code-cad` (STEP + STL) → `mesh-3dprint` (repair + printability) → slice.
- **Design → laser**: `code-cad` or `svg-2d-drafting` → `dxf-cad` (flatten/export DXF).
- **Cloud gen → print**: `meshy`/`hyper3d` (GLB) → `mesh-3dprint` (repair) → STL/3MF.
- **Sketch → 2D doc**: `svg-2d-drafting` (dimensioned sheet) and/or `dxf-cad` (CNC profile).

---

## 7. Scripts in this skill

- `scripts/detect_env.py` — stdlib-only toolchain probe → `env-report.json`. Never crashes.
- `scripts/route.py` — stdlib-only deterministic goal → skill/MCP router → `routing.json`. Supports `--demo`.

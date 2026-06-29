# Changelog

All notable changes to **claude-cad** are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/), and this
project adheres to [Semantic Versioning](https://semver.org/).

## [0.1.0] — 2026-06-29

### Added
- Initial release of the all-in-one CAD / 3D / 2D plugin.
- **Core MCP engine:** headless `build123d` parametric CAD server (`.mcp.json`), pinned to Python 3.12.
- **Six skills** (work on Claude Code, Claude Desktop, and Cowork):
  - `cad-orchestrator` — routes a CAD request to the right skill/MCP and degrades gracefully per surface.
  - `code-cad` — build123d parametric solids → STEP / STL / 3MF / GLB, with render + measure feedback.
  - `openscad-cad` — OpenSCAD models → multi-angle PNG + STL / 3MF / DXF / SVG.
  - `svg-2d-drafting` — dimensioned 2D technical drawings (title block, layers) → SVG / PNG / PDF.
  - `dxf-cad` — headless DXF authoring + inspection (ezdxf), no AutoCAD required.
  - `mesh-3dprint` — mesh repair, printability analysis, and slicing previews (trimesh).
- **Three subagents:** `cad-modeler`, `cad-reviewer`, `print-prep`.
- **Five commands:** `/claude-cad:cad-setup`, `/claude-cad:model3d`, `/claude-cad:draft2d`, `/claude-cad:dxf`, `/claude-cad:printprep`.
- **Optional power MCPs** catalog (`mcp/optional-servers.json`): Blender, FreeCAD, Rhino/Grasshopper, 3ds Max, Unity, plus cloud generators (Zoo, Meshy, Hyper3D Rodin) — wired in on demand by `/cad-setup`.
- **Desktop distribution:** `.mcpb` manifest and a `claude_desktop_config.json` snippet.
- **Cowork distribution:** `scripts/make-cowork-zips.sh` to package each skill for upload.
- SessionStart toolchain check hook and a beautiful README with a full platform matrix.

[0.1.0]: https://github.com/fed3c3sa/claude-cad/releases/tag/v0.1.0

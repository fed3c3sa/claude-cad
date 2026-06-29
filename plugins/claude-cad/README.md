# claude-cad (plugin)

The plugin package for **Claude CAD** — an all-in-one CAD/3D/2D toolkit. For the full product
overview, install guide, and platform matrix, see the [repository README](../../README.md).

This document is the **component reference + developer guide**.

---

## Component inventory

```
claude-cad/
├── .claude-plugin/plugin.json     # manifest (name, version, mcpServers → ./.mcp.json)
├── .mcp.json                      # CORE engine: build123d MCP (uv, pinned --python 3.12)
├── mcp/optional-servers.json      # reference catalog of opt-in power MCPs (not auto-loaded)
├── skills/                        # 6 model-invoked skills (work on every surface)
│   ├── cad-orchestrator/          # router: detect_env.py, route.py
│   ├── code-cad/                  # build123d: build/export/measure/snapshot + examples/bracket.py
│   ├── openscad-cad/              # OpenSCAD CLI: validate/render/export + examples/*.scad
│   ├── svg-2d-drafting/           # technical SVG: draft/dimension + examples/bracket-drawing.json
│   ├── dxf-cad/                   # ezdxf: dxf_write/dxf_read + examples/plate.json
│   └── mesh-3dprint/              # trimesh: analyze/repair/slice_preview
├── agents/                        # cad-modeler, cad-reviewer, print-prep
├── commands/                      # cad-setup, model3d, draft2d, dxf, printprep
├── hooks/hooks.json               # SessionStart → scripts/check-toolchain.sh
├── scripts/                       # check-toolchain.sh, make-cowork-zips.sh
├── desktop/                       # manifest.json (.mcpb) + README-desktop.md
├── CHANGELOG.md · LICENSE · README.md
```

Each skill is **self-contained** (a `SKILL.md` plus `scripts/`), so the same folder works as a
Claude Code plugin skill, a Cowork/Desktop skill upload, or a standalone CLI.

---

## Running the skill scripts directly

Every script is a standalone CLI with `--help`, an `--out <dir>` flag (default `./cad-output`), a
JSON summary on stdout, and a nonzero exit on failure. Dependencies are materialized on demand by
`uv` (or `pip`), so nothing is vendored.

```bash
# build123d (pin Python 3.12 — 3.13 has no OCCT wheels)
uv run --python 3.12 --with build123d --with trimesh --with numpy \
  skills/code-cad/scripts/export.py --script skills/code-cad/examples/bracket.py \
  --format step,stl --out /tmp/cc

# 2D drafting
uv run --python 3.12 --with svgwrite \
  skills/svg-2d-drafting/scripts/draft.py --demo --out /tmp/cc

# DXF round-trip
uv run --python 3.12 --with ezdxf --with matplotlib \
  skills/dxf-cad/scripts/dxf_write.py --demo --out /tmp/cc

# mesh printability
uv run --python 3.12 --with "trimesh[easy]" --with matplotlib \
  skills/mesh-3dprint/scripts/analyze.py --demo --out /tmp/cc

# environment probe (stdlib only)
uv run --python 3.12 skills/cad-orchestrator/scripts/detect_env.py
```

On Cowork/Desktop (no `uv`), the equivalent is `pip install <deps> && python scripts/<x>.py …`.

---

## Develop & test

```bash
# Load the plugin into a session without installing (note: this does NOT start plugin MCP servers)
claude --plugin-dir ./plugins/claude-cad

# Validate the manifest + component frontmatter (run before publishing)
claude plugin validate ./plugins/claude-cad --strict

# Reload after edits during a session
/reload-plugins
```

To exercise the **build123d MCP engine**, you must `claude plugin install claude-cad@claude-cad`
(the `--plugin-dir` flag deliberately doesn't launch plugin MCP servers).

## Versioning

`version` in `plugin.json` (and the marketplace entry) is the update key — **bump it on every
release** or users won't receive changes. Omit it only if you want every git commit to count as an
update. Keep `CHANGELOG.md` in sync.

## Adding an optional MCP

Add an entry to `mcp/optional-servers.json` (with `config`, `requires`, `platforms`, and a security
note). `/claude-cad:cad-setup` reads it to wire the server into the user's config — keep it
reference-only so the base install stays light and web-friendly.

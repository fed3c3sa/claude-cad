# Claude CAD on Claude Desktop

Claude Desktop doesn't use the Claude Code plugin system, so you install claude-cad on Desktop in
**two independent pieces**:

1. **The CAD engine** — the headless `build123d` MCP server (gives Claude STEP/STL/3MF export, measure & render).
2. **The Skills** — the six pure-code skills (2D drafting, DXF, mesh/print prep, OpenSCAD, code-CAD, router).

You can install either or both.

---

## Prerequisites

- **[uv](https://docs.astral.sh/uv/)** installed: `brew install uv` (macOS) or `curl -LsSf https://astral.sh/uv/install.sh | sh`.
- A paid plan (Pro/Max/Team/Enterprise) **with Code Execution enabled** is required to upload Skills.

> ⚠️ **Desktop launches apps with a minimal `PATH`.** A bare `uv` command often won't resolve.
> Always use the **absolute path** to `uv` in your config. Find it with `which uv`
> (commonly `/opt/homebrew/bin/uv` on Apple Silicon, `/usr/local/bin/uv` on Intel macOS,
> `~/.local/bin/uv` on Linux).

---

## 1. Install the CAD engine

### Option A — edit the config file (most reliable)

Open your Claude Desktop config:
- **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

Add (merge into any existing `mcpServers`):

```json
{
  "mcpServers": {
    "build123d": {
      "command": "/opt/homebrew/bin/uv",
      "args": ["tool", "run", "--python", "3.12", "build123d-mcp@latest"]
    }
  }
}
```

Replace the `command` with **your** absolute `uv` path. Save and **fully restart** Claude Desktop.
The first run downloads OpenCASCADE/VTK wheels (~500 MB) and may take a minute.

> No trailing commas, and the JSON must stay valid — Desktop silently ignores a malformed config.

### Option B — build and drag-install a `.mcpb` bundle

```bash
# from the plugin root (plugins/claude-cad)
npx @anthropic-ai/mcpb pack desktop        # produces desktop.mcpb (or claude-cad-engine.mcpb)
```

Then drag the generated `.mcpb` onto Claude Desktop (Settings → Extensions). `uv` must still be
installed and reachable; if the engine fails to start, fall back to Option A with the absolute path.

---

## 2. Install the Skills

From the plugin root, build the skill archives:

```bash
bash scripts/make-cowork-zips.sh        # writes dist/cowork/<skill>.zip
```

Then in Claude Desktop: **Settings → Customize → Skills → Upload**, and add each `.zip`
(`code-cad`, `openscad-cad`, `svg-2d-drafting`, `dxf-cad`, `mesh-3dprint`, `cad-orchestrator`).
The skills run in the Code Execution sandbox and produce real STEP/STL/DXF/SVG files.

---

## 3. (Optional) power MCPs

To add Blender, FreeCAD, Rhino, etc. on Desktop, copy the relevant block from
[`../mcp/optional-servers.json`](../mcp/optional-servers.json) into `claude_desktop_config.json`
(again using absolute paths), and follow that server's app-side setup. These run arbitrary code in
the host app — only add ones you trust.

---

## What works where

| Piece | Claude Desktop |
| :-- | :-- |
| 6 Skills (pure code) | ✅ via Skills upload (Code Execution + paid plan) |
| build123d engine (core MCP) | ✅ via config / `.mcpb` |
| Blender / FreeCAD / Rhino MCP | ✅ via config (local app required) |
| Slash commands & subagents | ❌ (Claude Code only) — use natural language; skills auto-trigger |

---
description: Set up the claude-cad toolchain and optionally wire in power MCP servers (Blender, FreeCAD, Rhino, …) and cloud generators.
argument-hint: "[optional: blender | freecad | rhino | 3dsmax | unity | zoo | meshy | rodin | check]"
disable-model-invocation: true
---

Run the **claude-cad setup** flow. Argument (optional): `$ARGUMENTS`.

## 1. Check the toolchain
Run the environment probe and report results clearly:
```
uv run --python 3.12 "${CLAUDE_PLUGIN_ROOT}/skills/cad-orchestrator/scripts/detect_env.py"
```
(or `bash "${CLAUDE_PLUGIN_ROOT}/scripts/check-toolchain.sh"`). Confirm: `uv` present, Python **3.12** available (required for the build123d engine — `python3` defaults to 3.13, which lacks OCCT wheels), and note whether `openscad` is installed. If `uv` is missing, tell the user to install it (`brew install uv` / `curl -LsSf https://astral.sh/uv/install.sh | sh`).

## 2. Explain what already works
Remind the user that the **6 skills work out of the box** on Claude Code, Desktop and Cowork (pure code → STEP/STL/3MF/DXF/SVG), and the **build123d MCP** core engine auto-starts on Claude Code/Desktop. Nothing else is required for everyday CAD.

## 3. Optionally wire a power MCP server
Only if the user asked (or `$ARGUMENTS` names one). Read the catalog:
```
"${CLAUDE_PLUGIN_ROOT}/mcp/optional-servers.json"
```
For the chosen server (e.g. Blender, FreeCAD, Rhino, 3ds Max, Unity, or cloud Zoo/Meshy/Rodin):
1. State its **requirements** and the **security note** (servers that run arbitrary code in the host app are local-trust only).
2. Show the ready-to-paste `config` block.
3. Add it for the user, choosing the correct surface:
   - **Claude Code:** `claude mcp add <name> -- <command> <args…>` (or add the block to the project `.mcp.json`).
   - **Claude Desktop:** append the block to `claude_desktop_config.json` using **absolute paths** (e.g. `/opt/homebrew/bin/uvx`), then tell them to restart Desktop.
4. For cloud services, walk them through getting the API key and storing it as the `env` value (never echo the key back).

## 4. Confirm
Summarize what is now enabled and how to invoke it. Do **not** enable anything the user didn't ask for, and never auto-add code-executing GUI servers without explicit confirmation.

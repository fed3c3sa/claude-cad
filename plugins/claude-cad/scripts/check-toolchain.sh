#!/usr/bin/env bash
# claude-cad SessionStart toolchain check.
# Prints a concise, single-line status so Claude knows what's available.
# Always exits 0 — this is informational and must never block a session.

set -u

have() { command -v "$1" >/dev/null 2>&1; }

# --- uv (drives the build123d engine + skill scripts) ---
if have uv; then
  UV_STATUS="uv $(uv --version 2>/dev/null | awk '{print $2}')"
  UV_OK=1
else
  UV_STATUS="uv MISSING"
  UV_OK=0
fi

# --- Python 3.12 (required for build123d / OCCT; python3 often defaults to 3.13) ---
if have python3.12; then
  PY_STATUS="python3.12 ✓"
  PY_OK=1
elif have uv; then
  # uv can auto-fetch a managed 3.12 on demand
  PY_STATUS="python3.12 via uv (auto)"
  PY_OK=1
else
  PY_STATUS="python3.12 MISSING"
  PY_OK=0
fi

# --- OpenSCAD (optional — only the openscad-cad skill needs it) ---
if have openscad || [ -x "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD" ]; then
  SCAD_STATUS="openscad ✓"
else
  SCAD_STATUS="openscad ✗ (optional)"
fi

if [ "$UV_OK" -eq 1 ] && [ "$PY_OK" -eq 1 ]; then
  echo "claude-cad ready · ${UV_STATUS} · ${PY_STATUS} · ${SCAD_STATUS}. Skills + build123d MCP available."
else
  echo "claude-cad: ${UV_STATUS} · ${PY_STATUS} · ${SCAD_STATUS}."
  [ "$UV_OK" -eq 0 ] && echo "  ⚠ Install uv to enable the CAD engine: 'brew install uv' or 'curl -LsSf https://astral.sh/uv/install.sh | sh'."
  [ "$PY_OK" -eq 0 ] && echo "  ⚠ Python 3.12 needed for build123d (3.13+ lacks OCCT wheels). Install it or let uv fetch it with --python 3.12."
fi

exit 0

"""Shared helpers for the openscad-cad skill.

Locates the OpenSCAD CLI binary across common install locations and provides a
thin subprocess wrapper. All path handling is relative to the caller's CWD/args
so the scripts run identically under `uv run` (plugin) and a portable sandbox.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from typing import List, Optional


# Human-readable, OS-specific install guidance surfaced whenever the binary is
# absent. Kept in one place so every script reports the same actionable hint.
INSTALL_HINTS = {
    "macOS": "brew install --cask openscad",
    "Debian/Ubuntu": "sudo apt install openscad",
    "Fedora": "sudo dnf install openscad",
    "Arch": "sudo pacman -S openscad",
    "Windows": "winget install OpenSCAD.OpenSCAD",
    "Any": "Download from https://openscad.org/downloads.html",
}


class OpenScadNotFound(Exception):
    """Raised when the OpenSCAD binary cannot be located."""


def find_openscad() -> str:
    """Return an absolute path to the OpenSCAD binary.

    Search order:
      1. The OPENSCAD environment variable (explicit override).
      2. `openscad` on PATH.
      3. Common macOS app bundle location.
      4. A couple of common Linux/Windows fallbacks.

    Raises OpenScadNotFound with install hints if nothing usable is found.
    """
    candidates: List[str] = []

    env_path = os.environ.get("OPENSCAD")
    if env_path:
        candidates.append(env_path)

    # `openscad` and the AppImage-style nightly name on PATH.
    for name in ("openscad", "OpenSCAD", "openscad-nightly"):
        found = shutil.which(name)
        if found:
            candidates.append(found)

    # macOS application bundles (stable + nightly).
    candidates.extend(
        [
            "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD",
            "/Applications/OpenSCAD-nightly.app/Contents/MacOS/OpenSCAD",
        ]
    )

    # Common Linux locations not always covered by PATH in minimal shells.
    candidates.extend(
        [
            "/usr/bin/openscad",
            "/usr/local/bin/openscad",
            "/snap/bin/openscad",
        ]
    )

    # Common Windows install location.
    candidates.append(r"C:\Program Files\OpenSCAD\openscad.exe")

    for cand in candidates:
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return os.path.abspath(cand)
        # `shutil.which` already returned an executable path, so a non-file
        # candidate that exists-as-which result is still usable.
        if cand and shutil.which(cand):
            return os.path.abspath(shutil.which(cand))

    raise OpenScadNotFound(
        "OpenSCAD binary not found. Install it and re-run.\n"
        + "\n".join(f"  {plat}: {cmd}" for plat, cmd in INSTALL_HINTS.items())
    )


def install_guidance_payload(extra: Optional[dict] = None) -> dict:
    """Build the standard JSON payload describing how to install OpenSCAD."""
    payload = {
        "ok": False,
        "error": "openscad_not_found",
        "message": "The OpenSCAD CLI binary was not found on this system.",
        "install": INSTALL_HINTS,
        "env_override": "Set the OPENSCAD environment variable to the binary path if installed in a custom location.",
    }
    if extra:
        payload.update(extra)
    return payload


def emit_install_guidance(extra: Optional[dict] = None) -> int:
    """Print the install-guidance JSON to stdout and return a nonzero exit code.

    Scripts call `sys.exit(emit_install_guidance())` so the graceful-degradation
    path is uniform: clean machine-readable JSON on stdout, nonzero exit.
    """
    print(
        "OpenSCAD is not installed. See the JSON below for install instructions.",
        file=sys.stderr,
    )
    print(json.dumps(install_guidance_payload(extra), indent=2))
    return 3  # distinct, nonzero exit code meaning "missing dependency"


def run_openscad(args: List[str], timeout: Optional[int] = 300) -> subprocess.CompletedProcess:
    """Run the OpenSCAD CLI with the given args and capture output.

    `args` is everything AFTER the binary path. Returns the CompletedProcess so
    callers can inspect returncode/stdout/stderr. Does NOT raise on nonzero exit
    (OpenSCAD uses stderr for warnings even on success).
    """
    binary = find_openscad()
    cmd = [binary, *args]
    print(f"+ {' '.join(cmd)}", file=sys.stderr)
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout,
    )


def ensure_out_dir(out: str) -> str:
    """Create the output directory if missing and return its absolute path."""
    abs_out = os.path.abspath(out)
    os.makedirs(abs_out, exist_ok=True)
    return abs_out

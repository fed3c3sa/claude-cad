#!/usr/bin/env bash
# Package each claude-cad skill into a .zip for upload to Cowork / claude.ai
# (Settings → Customize → Skills) or Claude Desktop's Skills uploader.
#
# Each archive contains the skill folder with its SKILL.md + scripts, e.g.
#   code-cad/SKILL.md, code-cad/scripts/..., code-cad/reference.md
#
# Usage:  bash scripts/make-cowork-zips.sh            # from the plugin root
#         bash scripts/make-cowork-zips.sh /out/dir   # custom output dir
set -euo pipefail

# Resolve the plugin root (parent of this script's dir) so it works from anywhere.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SKILLS_DIR="${PLUGIN_ROOT}/skills"
OUT_DIR="${1:-${PLUGIN_ROOT}/dist/cowork}"

if ! command -v zip >/dev/null 2>&1; then
  echo "Error: 'zip' is required but not found on PATH." >&2
  exit 1
fi
if [ ! -d "${SKILLS_DIR}" ]; then
  echo "Error: skills directory not found at ${SKILLS_DIR}" >&2
  exit 1
fi

mkdir -p "${OUT_DIR}"
echo "Packaging skills from ${SKILLS_DIR}"
echo "Output → ${OUT_DIR}"
count=0

for skill_path in "${SKILLS_DIR}"/*/; do
  skill="$(basename "${skill_path}")"
  if [ ! -f "${skill_path}/SKILL.md" ]; then
    echo "  skip ${skill} (no SKILL.md)"
    continue
  fi
  zip_path="${OUT_DIR}/${skill}.zip"
  rm -f "${zip_path}"
  # Zip from the skills dir so the archive root is the skill folder itself.
  ( cd "${SKILLS_DIR}" && zip -r -q -X "${zip_path}" "${skill}" \
      -x '*/__pycache__/*' -x '*.pyc' -x '*/.DS_Store' )
  echo "  ✓ ${skill}.zip"
  count=$((count + 1))
done

echo "Done — ${count} skill archive(s) written to ${OUT_DIR}"
echo "Upload these via claude.ai/Desktop → Settings → Customize → Skills (requires Code Execution + a paid plan)."

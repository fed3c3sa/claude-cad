---
description: Design a parametric 3D model from a natural-language description and export STEP/STL/3MF.
argument-hint: "<part description> [e.g. 'a 60x40x10mm mounting plate with four M4 holes 8mm from each corner']"
disable-model-invocation: true
---

Design and export a 3D model for this request: **$ARGUMENTS**

Use the **`code-cad`** skill (build123d) as the default engine — or the **`build123d` MCP** tools if available for a live build/measure/render loop. For constructive/script-style geometry, the **`openscad-cad`** skill is an alternative. For complex parts, delegate to the **`cad-modeler`** agent.

Steps:
1. Extract the parameters (dimensions, hole sizes/positions, features) and state assumptions (mm units unless specified).
2. Write a clean, **parametric** model (named variables at top).
3. `build` → `measure` (bounding box, volume, wall thickness) → `snapshot` (render PNGs). Iterate until the measurements match the request.
4. Export **STEP and STL** by default (add 3MF/GLB if useful). Report the exact output file paths and the measured key dimensions.
5. Offer a follow-up: `/claude-cad:printprep` to make it print-ready, or the `cad-reviewer` agent for an independent check.

Show the model code and the measured results — don't claim correctness without measuring.

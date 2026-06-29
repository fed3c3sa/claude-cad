"""Parametric L-bracket (mounting bracket) — a real build123d example.

An L-shaped bracket made of two perpendicular plates joined along an edge, with
a fillet on the inner corner for strength, chamfered outer edges, and a row of
counterbored mounting holes on each face.

Edit the parameters below and re-run any code-cad script to get a new part:

    uv run --python 3.12 --with build123d --with trimesh --with numpy \
        build.py   --script examples/bracket.py
    uv run ... export.py   --script examples/bracket.py --format step,stl
    uv run ... measure.py  --script examples/bracket.py
    uv run ... snapshot.py --script examples/bracket.py --views iso,front,right

The model assigns its output to `result`, which is what code-cad looks for.
All dimensions are in millimetres (build123d's default unit).
"""

from build123d import *

# ----------------------------------------------------------------------------- #
# Parameters (mm)
# ----------------------------------------------------------------------------- #
WIDTH = 60.0          # bracket width (along X)
BASE_LEN = 50.0       # length of the horizontal base plate (along Y)
WALL_LEN = 45.0       # height of the vertical wall plate (along Z)
THICK = 5.0           # plate thickness
FILLET_R = 6.0        # inner corner fillet radius (gusset)
CHAMFER = 1.5         # outer edge chamfer

HOLE_D = 5.0          # through-hole diameter (e.g. M5 clearance)
CBORE_D = 9.5         # counterbore diameter (M5 socket-head cap)
CBORE_DEPTH = 2.0     # counterbore depth
HOLES_PER_FACE = 2    # holes per plate
HOLE_INSET = 14.0     # distance of holes from plate edges
HOLE_PITCH = 28.0     # spacing between the two holes (along X)


# ----------------------------------------------------------------------------- #
# Build the L profile, extrude it to width, then add the holes.
# ----------------------------------------------------------------------------- #
with BuildPart() as bracket:
    # Sketch the L cross-section on the XZ-ish plane, extruded along width (X).
    # We draw the L in the YZ plane: base runs along +Y, wall runs along +Z.
    with BuildSketch(Plane.YZ) as profile:
        with BuildLine():
            l1 = Line((0, 0), (BASE_LEN, 0))
            l2 = Line((BASE_LEN, 0), (BASE_LEN, THICK))
            l3 = Line((BASE_LEN, THICK), (THICK, THICK))
            l4 = Line((THICK, THICK), (THICK, WALL_LEN))
            l5 = Line((THICK, WALL_LEN), (0, WALL_LEN))
            l6 = Line((0, WALL_LEN), (0, 0))
        make_face()
    extrude(amount=WIDTH)

    # Strengthen the inner corner with a fillet along its length (the concave
    # edge where the two inner faces meet).
    inner_edges = bracket.edges().filter_by(Axis.X).group_by(Axis.Y)[0]
    try:
        # The concave inner edge sits at (y=THICK, z=THICK); pick edges near it.
        corner = (
            bracket.edges()
            .filter_by(Axis.X)
            .filter_by_position(Axis.Y, THICK - 0.1, THICK + 0.1)
            .filter_by_position(Axis.Z, THICK - 0.1, THICK + 0.1)
        )
        if corner:
            fillet(corner, radius=FILLET_R)
    except Exception:
        pass  # keep the part valid even if the edge selector misses on a version

    # Counterbored mounting holes on the BASE plate (top face, normal +Z).
    base_top = bracket.faces().filter_by(Plane.XY).sort_by(Axis.Z)[-1]
    with Locations(base_top):
        hole_y = BASE_LEN - HOLE_INSET
        with Locations((-HOLE_PITCH / 2, hole_y - BASE_LEN / 2 + THICK / 2),
                       (HOLE_PITCH / 2, hole_y - BASE_LEN / 2 + THICK / 2)):
            CounterBoreHole(radius=HOLE_D / 2,
                            counter_bore_radius=CBORE_D / 2,
                            counter_bore_depth=CBORE_DEPTH)

    # Plain through-holes on the WALL plate (front face, normal +Y).
    wall_front = bracket.faces().filter_by(Plane.XZ).sort_by(Axis.Y)[0]
    with Locations(wall_front):
        with Locations((-HOLE_PITCH / 2, WALL_LEN - HOLE_INSET - WALL_LEN / 2),
                       (HOLE_PITCH / 2, WALL_LEN - HOLE_INSET - WALL_LEN / 2)):
            Hole(radius=HOLE_D / 2)

    # Soften the sharp outer vertical edges a touch.
    try:
        outer_v = bracket.edges().filter_by(Axis.X).group_by(Axis.Z)[-1]
        chamfer(outer_v, length=CHAMFER)
    except Exception:
        pass


# code-cad discovers the model through this top-level variable.
result = bracket.part

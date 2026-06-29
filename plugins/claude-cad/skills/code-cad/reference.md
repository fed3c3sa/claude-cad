# build123d cheat-sheet (code-cad)

Practical, copy-pasteable reference for writing models that `code-cad` can build,
measure, export and snapshot. All examples assume `from build123d import *` and
**millimetres** (the default unit). Tested against build123d 0.11.x (OCP kernel).

> **Golden rule for code-cad:** end your script with a top-level
> `result = <your part>` (it also accepts `part` / `obj`, or the last shape
> created). `<your part>` should be a `Solid`/`Part`/`Compound`, e.g. `bp.part`.

---

## 1. Two API styles

build123d offers two interchangeable styles. You can use either (or mix them).

### Builder style (context managers) — great for readability
```python
from build123d import *

with BuildPart() as bp:          # 3D solid context
    Box(40, 30, 10)
    with BuildSketch(bp.faces().sort_by(Axis.Z)[-1]):   # sketch on top face
        Circle(6)
    extrude(amount=-4, mode=Mode.SUBTRACT)              # pocket
result = bp.part
```

### Algebra style (operators) — concise, no `with`
```python
from build123d import *

part = Box(40, 30, 10) - Pos(0, 0, 3) * Cylinder(6, 4)   # box minus a hole
result = part
```
Operators: `+` fuse/union, `-` cut/difference, `&` intersect,
`*` apply a `Location`/`Pos`/`Rot` to a shape.

---

## 2. Builder contexts

| Context | Builds | Finished result |
|---|---|---|
| `BuildLine()` | 1D wires/edges | `.line` |
| `BuildSketch(plane_or_face)` | 2D faces | `.sketch` |
| `BuildPart()` | 3D solids | `.part` |

Sketches live on a `Plane` or an existing face; the part is built from extruded /
revolved / lofted sketches plus primitive solids.

```python
with BuildPart() as bp:
    with BuildSketch(Plane.XY) as sk:     # draw on the XY plane
        with BuildLine() as ln:
            Polyline((0, 0), (20, 0), (20, 10), (0, 10), close=True)
        make_face()                       # turn the closed wire into a face
    extrude(amount=5)
result = bp.part
```

---

## 3. Primitive solids & 2D shapes

```python
Box(length, width, height)            # centered at origin by default
Cylinder(radius, height)
Sphere(radius)
Cone(bottom_radius, top_radius, height)
Torus(major_radius, minor_radius)
Wedge(...)

# 2D (inside BuildSketch):
Rectangle(w, h); RectangleRounded(w, h, radius)
Circle(r); Ellipse(x_r, y_r)
RegularPolygon(radius, side_count)
SlotOverall(width, height); Text("Hi", font_size=8)
```
`align=` controls placement, e.g. `Box(40, 30, 10, align=(Align.CENTER, Align.CENTER, Align.MIN))`.

---

## 4. Core operations

```python
extrude(amount=5)                       # extrude active sketch (+/- = direction)
extrude(amount=4, mode=Mode.SUBTRACT)   # cut instead of add
revolve(axis=Axis.Z, revolution_arc=360)
loft()                                  # loft between 2+ sketches in a BuildPart
sweep()                                 # sweep a sketch along a BuildLine path

fillet(edges, radius=2)                 # round edges
chamfer(edges, length=1)                # bevel edges (or length, angle)

# Booleans are implicit via mode= or operators (+ - &). Explicit too:
add(other_shape)                        # fuse
```

### Selectors (which edges/faces to operate on)
```python
bp.edges()                              # all edges
bp.edges().filter_by(Axis.Z)            # edges parallel to Z
bp.edges().filter_by(GeomType.CIRCLE)   # circular edges (hole rims)
bp.faces().sort_by(Axis.Z)[-1]          # topmost face
bp.faces().filter_by(Plane.XY)          # faces lying in XY-type planes
bp.edges().group_by(Axis.Z)[0]          # lowest group of edges along Z
bp.edges().filter_by_position(Axis.Z, 0.0, 0.0)   # edges at z≈0
```

---

## 5. Holes (inside BuildPart, drilled at the active Locations)

```python
Hole(radius=2.5, depth=None)                       # through hole if depth=None
CounterBoreHole(radius=2.5, counter_bore_radius=5,
                counter_bore_depth=3, depth=None)   # socket-head cap screws
CounterSinkHole(radius=2.5, counter_sink_radius=5,
                counter_sink_angle=82)              # flat-head screws
```
Holes are cut along the local **-Z** of the current workplane, so first place a
sketch/location on the face you want to drill into (see §6).

---

## 6. Locations & Workplanes (where things happen)

```python
with Locations((10, 0, 0), (-10, 0, 0)):   # place the next op at 2 spots
    Cylinder(3, 10)

with PolarLocations(radius=20, count=6):    # 6 positions around a circle
    Hole(radius=2)

with GridLocations(x_spacing=10, y_spacing=10, x_count=3, y_count=2):
    Hole(radius=1.5)

# Sketch / drill on an existing face (its local XY = the face plane):
top = bp.faces().sort_by(Axis.Z)[-1]
with Locations(top):
    with Locations((5, 5), (-5, -5)):
        Hole(radius=2)
```
Built-in planes: `Plane.XY`, `Plane.YZ`, `Plane.XZ` (and `.offset(d)`,
`Plane(face)`). `Pos(x, y, z)` and `Rot(x, y, z)` build locations in algebra style.

---

## 7. Units

build123d works in **millimetres** by default. Just use numbers as mm. For
explicit unit handling in exporters there is `Unit.MM`, `Unit.CM`, `Unit.IN`,
etc. `code-cad` reports volume in mm³ and cm³ and all lengths in mm.

---

## 8. Exporters (what code-cad calls under the hood)

```python
from build123d import export_step, export_stl, export_gltf, Mesher, Unit

export_step(part, "part.step")                       # exact B-rep (CAD/CNC)
export_stl(part, "part.stl",                          # triangle mesh (3D print)
           tolerance=0.1, angular_tolerance=0.2)
export_gltf(part, "part.glb", unit=Unit.MM, binary=True)   # GLB for web viewers

m = Mesher()                                          # 3MF (modern 3D printing)
m.add_shape(part)
m.write("part.3mf")
```
Lower `tolerance` / `angular_tolerance` (and `linear_deflection` /
`angular_deflection` on `Mesher`/`export_gltf`) = finer, larger mesh.

---

## 9. Measuring (available on Solid/Part/Compound)

```python
part.volume            # mm^3
part.area              # mm^2 surface area
part.bounding_box()    # .min, .max (Vectors); size = max - min
part.center(CenterOf.MASS)            # center of mass Vector
len(part.solids()), len(part.faces()) # topology counts
len(part.edges()),  len(part.vertices())
part.is_valid()        # kernel validity check
```

---

## 10. A complete parametric pattern

```python
from build123d import *

# --- parameters (mm) ---
L, W, H, T, R = 60, 40, 20, 4, 3

with BuildPart() as bp:
    Box(L, W, H, align=(Align.CENTER, Align.CENTER, Align.MIN))
    # hollow it out from the top
    with BuildSketch(bp.faces().sort_by(Axis.Z)[-1]):
        Rectangle(L - 2 * T, W - 2 * T)
    extrude(amount=-(H - T), mode=Mode.SUBTRACT)
    # bolt holes near the corners of the floor
    with Locations(bp.faces().sort_by(Axis.Z)[0]):
        with GridLocations(L - 2 * R - 6, W - 2 * R - 6, 2, 2):
            Hole(radius=R)
    # soften the top rim
    fillet(bp.faces().sort_by(Axis.Z)[-1].edges(), radius=1.5)

result = bp.part   # <-- code-cad entry point
```

See `examples/bracket.py` in this skill for a fuller, real-world part
(L-bracket with an inner-corner fillet and counterbored + plain mounting holes).

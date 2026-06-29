# OpenSCAD essentials

OpenSCAD is a script-based, parametric CAD tool. A `.scad` file is a program that
declaratively describes geometry; the CLI compiles it to meshes (3D) or vectors
(2D). This reference covers the language features and CLI flags the skill uses.

---

## Modules and parameters

Modules are reusable, parameterizable geometry generators. Plain variables drive
parametric design.

```scad
width = 40;        // a parameter (free top-level variables are overridable via -D)
$fn = 48;          // global smoothness

module washer(od, id, t) {       // module with positional parameters
    linear_extrude(height = t)
        difference() {
            circle(d = od);
            circle(d = id);
        }
}

washer(20, 8, 3);                 // instantiate
washer(od = 30, id = 10, t = 4);  // named args also work
```

Notes:
- Variables are resolved at compile time (last assignment in a scope wins); they
  are not imperative mutable state.
- `children()` lets a module operate on the geometry passed in its `{ ... }` block.

### Special `$` variables — curve resolution
- `$fn` — fixed number of fragments per full circle (overrides `$fa`/`$fs`). e.g. `$fn = 64;`
- `$fa` — minimum fragment **angle** in degrees (default 12).
- `$fs` — minimum fragment **size** in mm (default 2).
- Effective fragments ≈ `max(min(360/$fa, circumference/$fs), 5)` unless `$fn` is set.
- Keep `$fn` modest while iterating; raise it only for final exports (renders/meshes get slower and larger).

---

## Primitives

- 3D: `cube([x,y,z], center=)`, `sphere(r=|d=)`, `cylinder(h=, r1=, r2=|d=)`, `polyhedron(...)`.
- 2D: `square([x,y], center=)`, `circle(r=|d=)`, `polygon(points=, paths=)`, `text(...)`.

---

## Transforms

Transforms apply to the geometry in their following block.

```scad
translate([x, y, z]) cube(5);
rotate([rx, ry, rz]) cylinder(h=10, r=2);   // degrees, around X/Y/Z
rotate(a = 45, v = [0,0,1]) square(10);      // angle around an axis
scale([sx, sy, sz]) sphere(3);
mirror([1, 0, 0]) child();
resize([10, 0, 0], auto=true) child();       // 0 = keep, auto scales proportionally
offset(r = 2) square(10);                    // 2D inflate/deflate (round corners)
offset(delta = 2, chamfer = true) square(10);
minkowski() { cube([10,10,2]); cylinder(r=2, h=1); }   // rounding via sum
hull() { translate([0,0,0]) circle(2); translate([20,0,0]) circle(2); }  // convex hull
```

---

## Boolean operations (CSG)

```scad
union()        { a(); b(); }   // combine (implicit for sibling top-level objects)
difference()   { a(); b(); }   // subtract every subsequent child from the first
intersection() { a(); b(); }   // keep only the overlap
```

Order matters for `difference()`: the **first** child is the body; all others are
cut away from it.

---

## 2D → 3D

```scad
// Extrude a 2D shape straight up (optionally twist/scale along the way).
linear_extrude(height = 10, twist = 90, scale = 0.5, center = false, slices = 60)
    square([10, 4], center = true);

// Revolve a 2D profile (must lie at x >= 0) around the Z axis.
rotate_extrude(angle = 360)
    translate([10, 0]) circle(r = 2);   // a torus
```

---

## `projection()` — 3D → 2D (for DXF/SVG export)

DXF and SVG exports require the **top-level geometry to be 2D**. `projection()`
flattens 3D geometry onto the XY plane:

```scad
projection(cut = false)   // flatten the silhouette (outline of the whole solid)
    my_solid();

projection(cut = true)    // take the planar slice where the solid crosses z = 0
    translate([0, 0, -5]) my_solid();
```

You can also build 2D geometry directly with 2D primitives + `offset()` and skip
`projection()` entirely. See `examples/plate2d.scad`.

---

## Other useful constructs

- `for (i = [0:n-1]) { ... }` and `for (i = [a:step:b])` — loops.
- `intersection_for(...)` — intersect all loop iterations.
- `if (cond) { ... } else { ... }` — conditionals.
- `module name(args, def=val)` / `function name(args) = expr;` — modules vs. functions.
- `import("part.stl" / "shape.dxf" / "shape.svg")` — bring in external geometry.
- `surface(file="heightmap.png")` — heightmap to 3D.
- `color("red") child();` — display color (ignored by mesh exports, kept in 3MF/AMF).

---

## CLI flags used by this skill

OpenSCAD infers the output format from the `-o` extension.

| Flag | Purpose |
|------|---------|
| `-o <file>` | Output file; extension picks the exporter (`.stl`, `.3mf`, `.off`, `.csg`, `.dxf`, `.svg`, `.png`). |
| `--hardwarnings` | Treat warnings as errors (nonzero exit). Used by `validate.py`. |
| `--camera tx,ty,tz,rx,ry,rz,dist` | Gimbal camera (translation, Euler rotation in degrees, distance). |
| `--viewall` | Auto-fit the camera so the whole model is visible. |
| `--autocenter` | Center the model in the view. |
| `--imgsize w,h` | PNG output dimensions in pixels. |
| `--colorscheme <name>` | Render color scheme (e.g. `Cornfield`, `Sunset`, `Tomorrow Night`). |
| `-D 'name=value'` | Override a top-level variable from the command line (parametric runs). |

Example raw invocations the scripts build:

```bash
# Validate
openscad -o /tmp/check.csg --hardwarnings model.scad

# Render an isometric PNG
openscad -o iso.png --camera 0,0,0,55,0,25,0 --viewall --autocenter \
         --imgsize 1024,768 --colorscheme Cornfield model.scad

# Export 3D and 2D
openscad -o model.stl model.scad
openscad -o plate.dxf plate2d.scad      # plate2d.scad top-level geometry is 2D
```

---

## Export format notes

- **STL** — universal mesh; binary by default. Best for 3D printing slicers.
- **3MF** — modern mesh container; preserves units/color better than STL.
- **OFF** — simple polygon mesh; handy for research/interchange.
- **CSG** — OpenSCAD's flattened constructive-solid-geometry tree (debug/inspection).
- **DXF** — 2D vector (AutoCAD interchange); for laser cutting / 2D CAM. Needs 2D geometry.
- **SVG** — 2D vector for web/illustration/laser. Needs 2D geometry.

If a DXF/SVG export fails with a "top-level geometry is 3D" style error, wrap the
model in `projection()` or build it from 2D primitives.

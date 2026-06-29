// box.scad — a small parametric demo box with a lid recess.
//
// Demonstrates: parameters, a reusable module, transforms (translate),
// booleans (difference), and rounded edges via minkowski().
//
// Render/validate/export with the openscad-cad skill scripts, e.g.:
//   openscad -o box.stl box.scad

// ---- Parameters (override on the CLI with -D, e.g. -D 'width=60') ----
width      = 40;   // outer X dimension (mm)
depth      = 30;   // outer Y dimension (mm)
height     = 20;   // outer Z dimension (mm)
wall       = 2;    // wall thickness (mm)
fillet     = 2;    // edge fillet radius (mm)
lid_gap    = 0.3;  // clearance for a future lid (mm)

// Smoothness of curved surfaces.
$fn = 48;

// A rounded rectangular cuboid built by inflating a smaller box with a sphere.
module rounded_box(size, r) {
    // Shrink the core box so the minkowski sum lands on the requested size.
    inner = [max(size[0] - 2 * r, 0.01),
             max(size[1] - 2 * r, 0.01),
             max(size[2] - 2 * r, 0.01)];
    minkowski() {
        translate([r, r, r]) cube(inner);
        sphere(r = r);
    }
}

// A hollow open-top box: outer rounded shell minus an inner cavity.
module open_box(w, d, h, t, r, gap) {
    difference() {
        rounded_box([w, d, h], r);
        // Carve the cavity, leaving floor + walls of thickness t and an open top.
        translate([t, t, t])
            cube([w - 2 * t + gap, d - 2 * t + gap, h]);  // open top: extend past h
    }
}

open_box(width, depth, height, wall, fillet, lid_gap);

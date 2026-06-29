// plate2d.scad — a 2D mounting plate suitable for DXF/SVG export.
//
// The TOP-LEVEL geometry is 2D, which is what dxf/svg export requires. We build
// a 3D part and flatten it with projection() so the same model also documents
// the projection() workflow. 2D primitives (square/circle) are used directly
// for the bolt pattern.
//
// Export with the openscad-cad skill scripts, e.g.:
//   openscad -o plate2d.dxf plate2d.scad
//   openscad -o plate2d.svg plate2d.scad

// ---- Parameters ----
plate_w    = 80;   // plate width (mm)
plate_h    = 50;   // plate height (mm)
corner_r   = 6;    // corner radius (mm)
hole_d     = 5;    // mounting hole diameter (mm)
hole_inset = 8;    // hole distance from each edge (mm)
slot_w     = 30;   // central slot width (mm)
slot_h     = 8;    // central slot height (mm)

$fn = 64;

// A rounded 2D rectangle using offset() (round outward then inward).
module rounded_rect_2d(w, h, r) {
    offset(r = r) offset(r = -r)
        square([w, h], center = true);
}

// The mounting-hole bolt pattern (one circle per corner).
module bolt_holes() {
    dx = plate_w / 2 - hole_inset;
    dy = plate_h / 2 - hole_inset;
    for (sx = [-1, 1], sy = [-1, 1])
        translate([sx * dx, sy * dy])
            circle(d = hole_d);
}

// 2D plate: rounded outline minus the bolt holes and a central slot.
module plate_2d() {
    difference() {
        rounded_rect_2d(plate_w, plate_h, corner_r);
        bolt_holes();
        // A rounded central slot.
        offset(r = slot_h / 2) offset(r = -slot_h / 2)
            square([slot_w, slot_h], center = true);
    }
}

// projection(cut=false) flattens any 3D solid placed inside it into 2D. Here we
// extrude the 2D plate and project it straight back down — a no-op result that
// proves the projection() round-trip and keeps top-level geometry 2D.
projection(cut = false)
    linear_extrude(height = 1)
        plate_2d();

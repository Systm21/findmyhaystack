// Pogo pin flashing jig for the YJ-15044 iBeacon (nRF51822), for FindMyHaystack.
//
// The board lies component side DOWN on four pogo pins (SWDCLK, SWDIO, GND, VDD).
// Three posts sit in the three edge notches of the board, so it cannot shift; a ring
// slides over the posts and presses the board onto the pins.
//
// Positions come from the seller's top view drawing and the PCB layout of the iBeacon
// step-by-step guide (both agree within ~0.5 mm). They scale with pcb_d:
// MEASURE YOUR BOARD (outer diameter across the round edge, not across a notch) and set pcb_d.
//
// Render:  openscad -D 'part="base"' -o base.stl yj15044_jig.scad   (part = base | ring | both)

part = "both";          // base | ring | both (preview)

/* [Board] */
pcb_d = 40.3;           // outer diameter of the PCB in mm  <-- measure and adjust
pcb_t = 1.0;            // PCB thickness
component_h = 3.0;      // free height for parts on the component side (chip, crystal, button)
rim = 1.6;              // width of the component-free edge the board rests on

/* [Pogo pins] */
pin_hole = 1.30;        // P75 pins: 1.02 mm barrel -> 1.30 mm hole (tested; P50: ~0.95)

/* [Fit] */
notch_clearance = 0.25; // posts are this much smaller than the notches (radius)
seat_clearance = 0.3;   // gap around the board in the seat (radius)
ring_clearance = 0.6;   // gap between posts and ring holes (radius)

/* [Base] */
base_d = 54;
plate_t = 6;            // plate that holds the pins
cavity_h = 12;          // free space under the plate for the pin tails and soldered wires
post_h = 9;             // posts above the board seat
$fn = 96;

R = pcb_d / 2;
ring_d = base_d;        // outer diameter of the ring

// Features of the board, normalised to its radius, seen from the COMPONENT side (as in the drawing),
// x to the right, y up (antenna at the top).
pins = [
    // name,   x/R,     y/R,     label
    ["SWDCLK",  0.2145,  0.2225, "CLK"],
    ["SWDIO",   0.2565,  0.1560, "DIO"],
    ["GND",    -0.1380, -0.5235, "GND"],   // large round GND pad at the bottom
    ["VDD",    -0.6320, -0.1940, "3V3"],   // left battery contact (slot), 3.3 V from the ST-Link
];
notch_r = 0.163;        // notch radius / R
notch_dist = 1.020;     // distance of the notch centre from the board centre / R
notch_angles = [150, 30, -90];
notch_shift = -1.0;     // mm, moves the notch centres (and posts) toward the board centre (tested)

// The board lies upside down in the jig: mirror x
function jig_xy(p) = [-p[0] * R, p[1] * R];

seat_z = cavity_h + plate_t + component_h;   // underside of the PCB

module board_outline(extra = 0) {
    difference() {
        circle(r = R + extra);
        for (a = notch_angles)
            translate((notch_dist * R + notch_shift) * [cos(180 - a), sin(180 - a)]) circle(r = notch_r * R - extra);
    }
}

module post_positions() {
    for (a = notch_angles) translate((notch_dist * R + notch_shift) * [cos(180 - a), sin(180 - a)]) children();
}

module base() {
    difference() {
        union() {
            cylinder(d = base_d, h = seat_z);
            // posts in the notches
            post_positions()
                cylinder(r = notch_r * R - notch_clearance, h = seat_z + post_h);
        }
        // seat for the board (shallow, so the posts do the locating)
        translate([0, 0, seat_z]) linear_extrude(post_h + 1) board_outline(seat_clearance);
        // pocket for the components, the board rests on its rim
        translate([0, 0, cavity_h + plate_t]) difference() {
            cylinder(r = R - rim, h = component_h + 0.001);
            post_positions() cylinder(r = notch_r * R - notch_clearance, h = component_h + 1);   // keep the posts solid
        }
        // cavity for pin tails and wires, open to the back
        translate([0, 0, -1]) cylinder(r = R - 2, h = cavity_h + 1);
        translate([-8, -base_d, -1]) cube([16, base_d, cavity_h * 0.7 + 1]);
        // pogo pin holes
        for (p = pins) translate(concat(jig_xy([p[1], p[2]]), -1)) cylinder(d = pin_hole, h = seat_z + 2, $fn = 24);
        // orientation mark: the antenna side of the board points here
        translate([0, R + 3.2, seat_z - 0.6]) linear_extrude(1)
            polygon([[-2.2, 0], [2.2, 0], [0, 3]]);
        translate([0, -R - 4.6, seat_z - 0.6]) linear_extrude(1)
            text("YJ-15044", size = 2.6, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
        // pin names on the underside, readable from below
        for (p = pins) translate(concat(jig_xy([p[1], p[2]]) + [0, -2.6], cavity_h - 0.5)) mirror([1, 0, 0])
            linear_extrude(1) text(p[3], size = 1.7, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
    }
}

module ring() {
    ring_h = 4;
    difference() {
        cylinder(d = ring_d, h = ring_h);
        translate([0, 0, -1]) cylinder(r = R - rim - 1.5, h = ring_h + 2);   // room for the battery holder
        post_positions() translate([0, 0, -1]) cylinder(r = notch_r * R - notch_clearance + ring_clearance, h = ring_h + 2);
    }
    // grip tabs
    for (a = [0, 180]) rotate(a) translate([ring_d / 2 - 2, -5, 0]) cube([7, 10, ring_h]);
}

if (part == "base") base();
else if (part == "ring") ring();
else {
    base();
    // board ghost and ring above it
    %translate([0, 0, seat_z]) linear_extrude(pcb_t) board_outline();
    translate([0, 0, seat_z + pcb_t + 6]) ring();
}

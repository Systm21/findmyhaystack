// Pogo pin flashing jig for the 25 mm "NRF51822-Beacon" by Radioland (CR2032, "beacon without case"),
// for FindMyHaystack.
//
// The board lies component side DOWN on four pogo pins (SWCLK, SWDIO, GND = BAT-, 3.3 V = BAT+).
// A round seat centres it, a post in the big notch keeps it from turning. Press the board onto the
// pins with a finger while flashing.
//
// Positions were measured in the (undistorted) photo of the Radioland datasheet, scaled to the
// 25.0 mm diameter given there. MEASURE YOUR BOARD and set pcb_d if it differs.
//
// Render:  openscad -o nrf51822_beacon_jig.stl nrf51822_beacon_jig.scad

part = "jig";           // jig | preview (with the board) | overlay (2D, component side, to compare with a photo)

/* [Board] */
pcb_d = 25.0;           // outer diameter of the PCB in mm  <-- measure and adjust
pcb_t = 1.0;            // PCB thickness
component_h = 3.0;      // free height under the board for the parts

/* [Pogo pins] */
pin_hole = 1.30;        // P75 pins: 1.02 mm barrel -> 1.30 mm hole (tested; P50: ~0.95)

/* [Fit] */
seat_clearance = 0.3;   // gap around the board in the seat (radius)
notch_clearance = 0.25; // the post is this much smaller than the notch (radius)

/* [Base] */
base_d = 44;
plate_t = 6;            // plate that holds the pins
cavity_h = 12;          // free space under the plate for the pin tails and soldered wires
cavity_d = 32;
guide_h = 4;            // seat wall above the board, guides it onto the pins
$fn = 96;

R = pcb_d / 2;
S = pcb_d / 25;         // all positions below are for a 25 mm board

// Seen from the COMPONENT side, big notch on the left, x to the right, y up, in mm from the centre.
pins = [
    // name,     x,      y,     label, label offset
    ["BAT+",  -9.40,   5.44,  "3V3", [ 3.6,  0.0]],
    ["BAT-",  -7.37,  -1.88,  "GND", [ 4.0,  0.0]],
    ["SWCLK",  6.06,  -9.87,  "CLK", [ 1.4,  2.4]],
    ["SWDIO",  2.18, -11.33,  "DIO", [-1.6,  2.4]],
];
notch_c = [-11.82, -0.53];   // big notch: centre and radius
notch_r = 3.59;
// Edge zones without parts, the board rests here: [from angle, to angle, inner radius]
ledges = [[-11, 138, 10.6], [157, 170, 10.7], [196, 206, 11.3], [260, 271, 11.1], [311, 322, 11.7]];
button = [-0.27, 0.11];      // push button: a bit more depth
finger_angles = [45, 232];   // openings to take the board out; the panel tabs of the board are here too
finger_w = 12.5;

seat_z = cavity_h + plate_t + component_h;   // underside of the PCB
top_z = seat_z + pcb_t + guide_h;            // top of the base

function at(p) = [p[0] * S, p[1] * S];
module flip() mirror([1, 0, 0]) children();  // component side view -> view into the jig

module sector(a0, a1, r) {
    n = ceil((a1 - a0) / 5);
    polygon(concat([[0, 0]], [for (i = [0:n]) let(a = a0 + (a1 - a0) * i / n) 1.5 * r * [cos(a), sin(a)]]));
}
module notch(extra = 0) translate(at(notch_c)) circle(r = notch_r * S + extra);
module board() difference() { circle(r = R); notch(); }
module ledge_2d() for (l = ledges) intersection() {
    difference() { circle(r = R + seat_clearance + 1); circle(r = l[2] * S); }
    sector(l[0], l[1], R + 2);
}
module pin_holes_2d() for (p = pins) translate(at([p[1], p[2]])) circle(d = pin_hole, $fn = 24);

module jig() {
    difference() {
        union() {
            difference() {
                cylinder(d = base_d, h = top_z);
                // seat and pocket for the parts, with the post in the big notch
                flip() translate([0, 0, cavity_h + plate_t]) linear_extrude(top_z) difference() {
                    circle(r = R + seat_clearance);
                    notch(-notch_clearance);
                }
            }
            // the board rests on these ledges
            flip() translate([0, 0, cavity_h + plate_t - 1]) linear_extrude(component_h + 1) ledge_2d();
        }
        flip() {
            translate(concat(at(button), cavity_h + plate_t - 1.5)) cylinder(d = 7, h = 2);
            // finger openings
            for (a = finger_angles) rotate(a) {
                translate([R - 1.5, -finger_w / 2, seat_z]) cube([base_d, finger_w, top_z]);
                translate([R - 0.2, -3, seat_z - 1.5]) cube([base_d, 6, top_z]);   // for a fingernail under the edge
            }
            translate([0, 0, -1]) linear_extrude(top_z) pin_holes_2d();
            // pin names on the underside, readable from below
            for (p = pins) translate(concat(at([p[1], p[2]]) + p[4], cavity_h - 0.01))
                linear_extrude(0.6) text(p[3], size = 2.0, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
        }
        // cavity for pin tails and wires, open to the back
        translate([0, 0, -1]) cylinder(d = cavity_d, h = cavity_h + 1);
        translate([-8, -base_d, -1]) cube([16, base_d, cavity_h * 0.7 + 1]);
        // marks on the top: arrow at the big notch
        translate([R + 6.6, 0, top_z - 0.6]) linear_extrude(1) polygon([[-3, 0], [0, 2.2], [0, -2.2]]);
        translate([1.5, R + 5, top_z - 0.6]) linear_extrude(1)
            text("PARTS DOWN", size = 1.8, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
    }
}

if (part == "overlay") { ledge_2d(); pin_holes_2d(); }
else if (part == "check_board") intersection() { jig(); flip() translate([0, 0, seat_z + 0.001]) linear_extrude(pcb_t) board(); }
else {
    jig();
    if (part == "preview") %flip() translate([0, 0, seat_z]) linear_extrude(pcb_t) board();
}

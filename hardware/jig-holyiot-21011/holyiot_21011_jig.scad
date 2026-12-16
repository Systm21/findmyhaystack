// Pogo pin flashing jig for the HOLYIOT-21011 beacon (nRF52810, CR2032), for FindMyHaystack.
//
// The board lies component side DOWN on four pogo pins (DIO, CLK, GND, VDD).
// A round seat centres it, three keys in the recesses of the board edge keep it from turning. One
// recess is wider than the others, so the board only fits in one position. Press it onto the pins
// with a finger while flashing.
//
// Positions were measured in the seller's top view photo and in a photo of a real board (they agree
// within 0.15 mm). Scale: 0.4 mm lead pitch of the chip and the size given by the seller,
// 27.22 x 27.60 mm. MEASURE YOUR BOARD (round edge, not across a recess) and set pcb_d if it differs.
//
// Render:  openscad -o holyiot_21011_jig.stl holyiot_21011_jig.scad

part = "jig";           // jig | preview (with the board) | overlay (2D, component side, to compare with a photo)

/* [Board] */
pcb_d = 27.4;           // outer diameter of the PCB in mm  <-- measure and adjust
pcb_t = 1.0;            // PCB thickness
component_h = 3.0;      // free height under the board for the parts

/* [Pogo pins] */
pin_hole = 1.30;        // P75 pins: 1.02 mm barrel -> 1.30 mm hole (tested; P50: ~0.95)

/* [Fit] */
seat_clearance = 0.4;   // gap around the board in the seat (radius); 0.3 was just too tight
key_clearance = 0.3;    // gap between the keys and the recesses, on all sides

/* [Base] */
base_d = 46;
plate_t = 6;            // plate that holds the pins
cavity_h = 12;          // free space under the plate for the pin tails and soldered wires
cavity_d = 33;
guide_h = 4;            // seat wall above the board, guides it onto the pins
$fn = 120;

R = pcb_d / 2;
S = pcb_d / 27.4;       // all positions below are for a 27.4 mm board

// Seen from the COMPONENT side, lettering upright, x to the right, y up, in mm from the centre.
pins = [
    // name,   x,      y,     label, label offset
    ["GND", -11.30,  -5.19,  "GND", [ 2.2,  2.3]],
    ["VDD",  -9.26,  -6.38,  "3V3", [ 2.9, -1.9]],
    ["DIO",  11.75,  -3.38,  "DIO", [-1.8,  2.2]],
    ["CLK",  11.20,  -5.27,  "CLK", [-3.3, -1.5]],
];
// Recesses in the board edge: [from angle, to angle]; the edge is at recess_r there
recesses = [[-12.3, 16], [106.7, 134.5], [220.5, 259.5]];
recess_r = 0.945;            // of R
// Edge zones without parts, the board rests here: [from angle, to angle, inner radius]
ledges = [[6, 104, 12.3], [137, 197, 11.9], [251.5, 258.5, 12.1], [273, 281, 13.0]];
button = [-0.13, 0.5];       // push button: a bit more depth
finger_angles = [162, 318];  // openings to take the board out
finger_w = 12.5;

seat_z = cavity_h + plate_t + component_h;   // underside of the PCB
top_z = seat_z + pcb_t + guide_h;            // top of the jig

function at(p) = [p[0] * S, p[1] * S];
module flip() mirror([1, 0, 0]) children();  // component side view -> view into the jig

module sector(a0, a1, r) {
    n = ceil((a1 - a0) / 5);
    polygon(concat([[0, 0]], [for (i = [0:n]) let(a = a0 + (a1 - a0) * i / n) 1.5 * r * [cos(a), sin(a)]]));
}
// The recesses, or with a gap > 0 the keys that fit into them
module recess_2d(gap = 0) for (a = recesses) difference() {
    sector(a[0] + gap / R * 180 / PI, a[1] - gap / R * 180 / PI, R + 1);
    circle(r = recess_r * R + gap);
}
module board() difference() { circle(r = R); recess_2d(); }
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
                // seat and pocket for the parts, with the keys
                flip() translate([0, 0, cavity_h + plate_t]) linear_extrude(top_z) difference() {
                    circle(r = R + seat_clearance);
                    recess_2d(key_clearance);
                }
            }
            // the board rests on these ledges
            flip() translate([0, 0, cavity_h + plate_t - 1]) linear_extrude(component_h + 1) ledge_2d();
        }
        flip() {
            translate(concat(at(button), cavity_h + plate_t - 1.5)) cylinder(d = 7.6, h = 2);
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
        // marks on the top: arrow at the wide recess
        flip() rotate(240) translate([R + 6.4, 0, top_z - 0.6]) linear_extrude(1) polygon([[-3, 0], [0, 2.2], [0, -2.2]]);
        translate([0, R + 4.8, top_z - 0.6]) linear_extrude(1)
            text("PARTS DOWN", size = 1.8, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
        translate([0, -R - 4.8, top_z - 0.6]) linear_extrude(1)
            text("21011", size = 2.2, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
    }
}

if (part == "overlay") { ledge_2d(); pin_holes_2d(); intersection() { recess_2d(key_clearance); circle(r = R + 2); } }
else if (part == "check_board") intersection() { jig(); flip() translate([0, 0, seat_z + 0.001]) linear_extrude(pcb_t) board(); }
else {
    jig();
    if (part == "preview") %flip() translate([0, 0, seat_z]) linear_extrude(pcb_t) board();
}

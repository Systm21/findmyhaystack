# Flashing jig for the YJ-15044 iBeacon

A pogo pin jig for the round nRF51822 beacon labeled **YJ-15044-Ibeacon** (the waterproof one from the
[iBeacon step-by-step guide](https://github.com/acalatrava/openhaystack-firmware/blob/main/apps/openhaystack-alternative/iBeacon%20StepByStep.md)).
No more soldering wires to the board: put it in, press, flash with [FindMyHaystack Studio](../../studio/README.md).

<img src="preview.png" width="500" alt="Jig with the four pogo pins" />

Printed and tested; [view the STL in 3D](yj15044_jig.stl).

* The board lies **component side down** on four pogo pins: SWDCLK, SWDIO, GND (the large round pad at the bottom)
  and VDD (the left battery contact).
* Three posts sit in the three notches of the board edge, so it cannot shift.
* You press the board onto the pins with a finger while flashing.

## Before you print: measure your board

The positions were taken from the seller's top view drawing and the PCB layout of the guide (both agree within
about 0.5 mm) and scale with the board diameter. Measure the **outer diameter of the round edge** (not across a notch)
and compare it with `pcb_d` in `yj15044_jig.scad` (40.3 mm, confirmed on a real board). If yours differs, change it and export the
STL again:

```
openscad -o yj15044_jig.stl yj15044_jig.scad
```

Other parameters: `pcb_t` (board thickness), `component_h` (free height under the board), `pin_hole`
(1.30 mm for P75 pins, tested; ~0.95 mm for P50), `notch_shift` (moves the posts toward the centre; -1.0 mm
fits a real board better than the drawing) and the clearances for the posts and the seat.

## Parts

* 4 pogo pins **P75-B1** (spear tip, 1.02 mm barrel, 16.5 mm) – or P75-E2/H for the VDD slot
* ST-Link V2 and 4 Dupont wires
* a drop of superglue

## Build

1. Print the jig (PLA, 0.2 mm layers, **with supports** for the hollow underside). Clean the pin holes with a 1.3 mm drill if needed.
2. Push the pins in from the top until their tips stand about **1.5 mm above the board seat**.
   Fix them with superglue from below.
3. Solder the wires to the pin tails (labels on the underside: CLK, DIO, GND, 3V3) and connect them to the ST-Link:
   SWCLK, SWDIO, GND, 3.3V.

## Use

1. Take the battery out.
2. Put the board in **component side down, antenna toward the triangle mark**. The notches are 120° apart,
   so the board also fits in the other two positions – only the marked one is right.
3. Press the board down with a finger and keep it there while you run *Check connection* and *Flash Tag* in the Studio.

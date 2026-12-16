# Flashing jig for the HOLYIOT-21011 beacon

A pogo pin jig for the round nRF52810 beacon labeled **HOLYIOT-21011-V1.0** (CR2032, black waterproof case with or
without a loop, also [sold as a bare board](https://de.aliexpress.com/item/1005004271242371.html)).

<img src="preview.png" width="500" alt="Jig with the four pogo pins" />

Printed and tested; [view the STL in 3D](holyiot_21011_jig.stl). The first print was a little tight, so the seat is now 0.2 mm wider.

* The board lies **component side down** on four pogo pins: DIO, CLK, GND and VDD.
* A round seat centres it, three keys in the recesses of the board edge keep it from turning. One recess is wider
  than the others, so the board only fits in one position.
* You press the board onto the pins with a finger while flashing.

> [!WARNING]
> Choose **nRF52810** as the hardware in the Studio (v1.1.0 or newer). The firmware for the nRF52832 cannot start on this
> chip. Flashing erases the original firmware for good.

## Before you print: measure your board

The positions were measured in the seller's photo and in a photo of a real board; both agree within 0.15 mm. The
seller gives 27.22 x 27.60 mm as the size. Measure the **round edge** (not across a recess) and compare it with `pcb_d`
in `holyiot_21011_jig.scad` (27.4 mm; anything from 27.2 to 27.8 mm should fit). If yours differs, change it and
export the STL again:

```
openscad -o holyiot_21011_jig.stl holyiot_21011_jig.scad
```

Other parameters: `component_h` (free height under the board), `pin_hole` (1.30 mm for P75 pins, tested; ~0.95 mm for
P50) and the clearances.

## Parts

* 4 pogo pins **P75-B1** (spear tip, 1.02 mm barrel, 16.5 mm)
* ST-Link V2 and 4 Dupont wires
* a drop of superglue

## Build

1. Print the jig as it is in the STL (PLA, 0.2 mm layers, **with supports** for the hollow underside).
2. Check the fit **before you glue**: the board must drop into the seat, and the four holes must be centred under the pads.
3. Push the pins in from the top until their tips stand about **1.5 mm above the ledges the board rests on**.
   Fix them with superglue from below.
4. Solder the wires to the pin tails (labels on the underside: GND, 3V3, DIO, CLK) and connect them to the ST-Link:
   GND, 3.3V, SWDIO, SWCLK. The pins sit in close pairs, so insulate the solder joints.

## Use

1. Take the board out of the case and the battery out of its holder.
2. Put the board in **component side down**, the widest recess at the arrow.
3. Press the board down with a finger and keep it there while you run *Check connection* and *Flash Tag* in the Studio.
4. Lift the board out at the two finger openings.

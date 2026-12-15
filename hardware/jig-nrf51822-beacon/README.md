# Flashing jig for the 25 mm NRF51822-Beacon ("beacon without case")

A pogo pin jig for the small round nRF51822 beacon by Radioland, the one shown as *Beacon without case* in
[FindMyHaystack Studio](../../studio/README.md) ([pinout](../../studio/ui/img/pinout_beacon.jpg)). For the larger
waterproof one see the [YJ-15044 jig](../jig-yj15044/README.md).

<img src="preview.png" width="500" alt="Jig with the four pogo pins" />

Printed and tested; [view the STL in 3D](nrf51822_beacon_jig.stl).

* The board lies **component side down** on four pogo pins: SWCLK, SWDIO, GND (BAT-) and 3.3 V (BAT+).
* A round seat centres it, a post in the big notch keeps it from turning.
* You press the board onto the pins with a finger while flashing.

> [!WARNING]
> There are look-alikes with the same outline but **other pad positions**, e.g. a version with an additional sensor next
> to the notch. Compare your board with the pinout first: with the notch on the left, BAT+ is right above it, BAT- right
> beside it, SWDIO and SWCLK are at the bottom right edge. On a different board 3.3 V could end up on the wrong pad.

## Before you print: measure your board

The pad positions were measured in the photo of the
[Radioland datasheet](http://myosuploads3.banggood.com/products/20200316/2020031603025251822beacon.pdf), scaled to the
25.0 mm diameter given there. If yours differs, set `pcb_d` in `nrf51822_beacon_jig.scad` and export the STL again:

```
openscad -o nrf51822_beacon_jig.stl nrf51822_beacon_jig.scad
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
4. Solder the wires to the pin tails (labels on the underside: CLK, DIO, GND, 3V3) and connect them to the ST-Link:
   SWCLK, SWDIO, GND, 3.3V.

## Use

1. Take the battery out.
2. Put the board in **component side down**, the big notch over the post (arrow).
3. Press the board down with a finger and keep it there while you run *Check connection* and *Flash Tag* in the Studio.
4. Lift the board out at the two finger openings.

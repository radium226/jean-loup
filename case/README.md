# Case

The case holds the Raspberry Pi Zero 2 W, the PiSugar 3 with its 1200 mAh battery, and a Camera Module 3 (the standard one, not the wide one). It's drawn with [FreeCAD](https://www.freecad.org/) and 3D printed, in two parts: the box and its lid. It measures 85 x 38 x 45 mm, without the loops.

> [!WARNING]
> It has never been printed. The sizes come from the official drawings of the Raspberry Pi and of the camera, and from the 3D models of PiSugar, not from the real parts.

It's used upright, with the USB-C port near the bottom, so that the pictures are the right way up. An elastic band of up to 10 mm goes through the two loops of the lid, and around a stake or a pot.

On the side, from top to bottom: the power button, the four LEDs, the programmable button, and the USB-C port to charge the battery. The SD card and the ports of the Raspberry Pi are only reachable when everything is taken out.

## Build

`mise //case:build` needs FreeCAD (`pacman -S freecad`), so `mise //:build` doesn't call it. It checks that nothing collides, and creates in `build/`:

* `box.stl` and `lid.stl`, to print
* `box.step` and `lid.step`, for another CAD program

## Change it

Open `case.FCStd` in FreeCAD. All the sizes are in the `Dimensions` spreadsheet: changing one updates the whole case. The `Hardware` group contains the electronics, simplified, and is not printed.

## Print

The files are already the right way round: the box on its front, the lid on its back.

* PLA, with a 0.4 mm nozzle and layers of 0.2 mm
* 4 walls, and 25 % of infill
* No supports

Before anything else, hold the boards against the printed box: the holes, the USB-C port and the buttons must face each other.

## Assemble

| Screws | For |
| --- | --- |
| 4 x M2 x 10 mm, with nuts | The camera |
| 4 x M2.5 x 25 mm, with nuts | The Raspberry Pi and the PiSugar |
| 4 x M2.5 x 12 mm, with nuts | The lid |

The heads are at most 5 mm wide for M2.5, and 4 mm for M2. The camera also needs the cable of the Raspberry Pi Zero: 22 pins on one side and 15 on the other. It's 200 mm long, much more than needed, so it goes all around the electronics. From 185 to 235 mm is fine.

The cable leaves the Raspberry Pi at the bottom, goes up behind the battery, over the SD card, down between the Raspberry Pi and the camera, and turns back up into the camera. Never fold it sharply.

1. Slide the 4 nuts of the lid in the slots of the corner posts
2. Plug the cable in the camera, then screw the camera from the front, with its connector towards the USB-C port. The nuts are behind its board. Don't tighten too much
3. Let the cable turn back behind the camera, and come out of the box at the top
4. Put the PiSugar under the Raspberry Pi, with the battery aside. Put their top in the box, over the cable, and keep their bottom out of it
5. Bring the cable down behind them, and plug it in the Raspberry Pi while there is still room. Its latch is fragile
6. Lower the boards, push the 4 long screws from the front through both of them, and put the nuts behind the PiSugar. They must not touch its components
7. Slide the battery between the PiSugar and the cable, where no end of a screw can touch it
8. Screw the lid, without pinching the cable

This order has not been tried yet.

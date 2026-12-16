# Printed cases

Cases for the Raspberry Pi, the USB relay with the pump socket, and the ADS1115 board.

![Pi 4 case and lid, Pi 5 case, relay box, ADS1115 box, Pi 3 case](preview.png)

**Status:** checked on the computer against models of the boards, plugs and cables. No
part has been printed yet. Print one box first and test the fit.

**These cases are not waterproof.** They only keep off the odd drip. Mount them above
the highest water level, as the guide says.

## What to print

Print a base and a lid for each box you need.

| Box | Files in [`stl`](stl) | Size (mm) | When you need it |
|---|---|---|---|
| Pi 3B+ | `pi3_case_base`, `pi3_case_lid` | 92 x 76 x 34 | Choose the one for **your** Pi. |
| Pi 4 | `pi4_case_base`, `pi4_case_lid` | 92 x 76 x 34 | The ports are in different places |
| Pi 5 | `pi5_case_base`, `pi5_case_lid` | 92 x 76 x 34 | |
| Tall lid for a Grove Base Hat | `pi3_case_lid_tall`, `pi4_case_lid_tall`, `pi5_case_lid_tall` | 92 x 76 x 52 with the base | Print it **instead of** the normal Pi lid |
| Relay and pump socket | `relay_box_base`, `relay_box_lid` | 76 x 64 x 30 | One per pump (LCUS-1 relay only) |
| ADS1115 | `ads_box_base`, `ads_box_lid` | 60 x 56 x 31 | Only with an ADS1115 |

The Pi cases leave 24 mm above the board, enough for jumper wires on the pins or a low
cooler. They don't fit a Pi Zero. The tall lid leaves 42 mm, for a Grove Base Hat with its
cables plugged in. I couldn't find the exact height of the HAT's plugs, so that room is an
estimate.

![Tall lid as printed, and fitted on the Pi 4 case](preview_tall_lid.png)

## Print settings

- **PETG**, 0.2 mm layers, 3 walls, 20% infill. PLA works indoors but can soften near a
  hot Pi or in a sunny window.
- **No supports.** Print every part as it is in the file. Lids lie upside down.
- Use a 3-5 mm brim if corners lift.

## Other parts

| Part | For |
|---|---|
| M3 x 10 mm screws, 4 per box | Lids. They cut their own thread, so don't overtighten |
| M2.5 x 6 mm screws, 4 | Holding the Pi |
| Cable ties, up to 4 mm wide, 5 per relay box and 2 per ADS1115 box | Holding boards and cables |
| Short USB-A extension cable, one per relay box | Relay to Pi |
| Stick-on rubber feet, 4 per Pi case | Lets air in through the floor |

## Assembly

**Pi case**

1. Take the microSD card **out** of the Pi. It can break if it is in while you fit the board.
2. Lower the Pi straight down, fix it with the four M2.5 screws, then push the card in
   through the slot.
3. Lead any sensor wires through the gap at the top of the long wall.
4. With a Grove Base Hat, press it on now, plug in the probes and lay their cables in the
   gap. The screws for the tall lid go down the four deep corner holes.
5. Fit the lid so that its tab closes the space above the power and video ports.

**Relay box.** Have everything unplugged. Wire it as shown in section 3.1 of the
[guide](../smartgarden_pi/GUIDE.md).

1. Put the relay in the narrower lane, with its USB plug out through the end wall.
2. Put the **female** screw-terminal adapter in the wider lane, with its socket facing
   the opening at the other end.
3. Bring the two charger wires in through the small opening beside the relay's plug.
4. Hold the relay, adapter and wires down with cable ties through the floor slots. The
   ties must not press on the relay's screws or touch bare metal.
5. Tug each wire gently. Nothing should move. Then fit the lid.
6. Connect the relay to the Pi with the extension cable.

**ADS1115 box**

1. Set the board between the corner posts with its pins up. Fix two corners with a
   little hot glue.
2. Bring the Pi's wires in at one end and the sensor wires at the other. Tie each bundle
   to the floor.

## If something doesn't fit

Relay, adapter and ADS1115 boards differ between sellers, so **measure yours before
printing**. The relay box takes a relay board up to about 18 mm wide and an adapter up to
50 x 22 x 12 mm. The ADS1115 box takes boards up to 28.5 x 18.5 mm.

To change a size, open `smartgarden_cases.scad` in the free program
[OpenSCAD](https://openscad.org), change the numbers at the top, press F6, and export the
STL. `build_stls.sh` rebuilds all of them.

| Problem | Change |
|---|---|
| Lid too tight or too loose | `clearance` (0.25) |
| Screws too tight or too loose | `m3_pilot`, `m25_pilot` |
| Relay or adapter doesn't fit | `relay_box_length`, `relay_lane`, `socket_lane` |
| Cables press on the tall lid | `hat_extra` (18) |
| ADS1115 doesn't fit | `ads_board` |

Pi port positions come from Raspberry Pi's official drawings for the
[3B+](https://datasheets.raspberrypi.com/rpi3/raspberry-pi-3-b-plus-mechanical-drawing.pdf),
[4](https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-mechanical-drawing.pdf) and
[5](https://datasheets.raspberrypi.com/rpi5/raspberry-pi-5-mechanical-drawing.pdf).

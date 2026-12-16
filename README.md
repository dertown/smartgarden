# SmartGarden Pi

A Raspberry Pi app that reads soil moisture and waters your plants with USB pumps.
You control it from a web page on your phone or computer.

- Reads Bluetooth soil sensors (Xiaomi Flower Care, BTHome) or wired capacitive probes
- Works with the plug-in Grove Base Hat, so wired probes need no soldering
- Switches USB water pumps through a USB relay
- Shows moisture charts, with watering by hand or automatic
- Limits watering per run and per day, and stops if watering isn't working

**Status:** tested with simulated hardware only. Follow the tests in the guide before
you rely on it.

**On this page:** [Get started](#get-started) ·
[Build and pair the sensors](#build-and-pair-the-sensors) ·
[Gear list (Canada)](#gear-list-canada) · [Printed cases](#printed-cases)

## Get started

Read the **[build and setup guide](smartgarden_pi/GUIDE.md)** for parts, wiring and
setup. On the Pi:

```bash
sudo apt install -y git
git clone https://github.com/dertown/smartgarden.git
cd smartgarden/smartgarden_pi
bash install.sh
sudo reboot
```

Where the guide says `~/smartgarden_pi`, use `~/smartgarden/smartgarden_pi`.

## Build and pair the sensors

Pick **one** type for each plant:

| Type | Soldering | Best for |
|---|---|---|
| [Bluetooth](#bluetooth-sensor-flower-care-or-similar) | None | A few indoor pots near the Pi |
| [Wired, with a Grove Base Hat](#wired-sensor-with-a-grove-base-hat-no-soldering) | None | Up to four pots close together |
| [Wired, with an ADS1115 board](#wired-sensor-capacitive-probe-and-ads1115-board) | Often the board's pins | The cheapest wired parts, or probes you already have |

### Bluetooth sensor (Flower Care or similar)

There is nothing to build, and **no pairing code or PIN**. Don't pair it in the Pi's
Bluetooth menu. "Pairing" here means giving the app the sensor's address.

1. Pull out the battery tab, or fit a CR2032 battery.
2. Push the prongs into the soil up to the line, near the roots and away from where the
   water lands. Keep the sensor within about 5 m of the Pi to start.
3. Close the sensor's phone app. If the sensor is connected to a phone, the Pi can't
   read it.
4. On the Pi, after running the installer and restarting, look for the sensor:

   ```bash
   cd ~/smartgarden/smartgarden_pi
   .venv/bin/python -m smartgarden scan
   ```

   You should see a line like this:

   ```
     C4:7C:8D:12:34:56  Flower care  ->  "type": "flowercare"
   ```

5. Open the settings with `nano config.json`. Put that address and type in the plant's
   `sensor` line, then save with Ctrl+O, Enter, Ctrl+X:

   ```json
   "sensor": { "type": "flowercare", "address": "C4:7C:8D:12:34:56" }
   ```

6. Once every plant in the file has its own sensor, test them all:

   ```bash
   .venv/bin/python -m smartgarden check
   ```

**More than one sensor?** They look the same in the list. Put the battery in one at a
time, scan, and write each address on its sensor.

**Not in the list?** Move it closer, try a new battery, and check that the phone app is
fully closed. If it still doesn't appear, it is probably a model the app can't read.

### Wired sensor with a Grove Base Hat (no soldering)

The Grove Base Hat is a board that presses onto the Pi's pins. Each probe plugs into it
with a cable. It reads up to four probes.

1. **Seal the probe.** Cover the electronics at its top, and its cut edges, with clear
   nail varnish. Keep varnish out of the white socket. Let it dry.
2. **Switch the Pi off and unplug it.** If you use the printed case, fix the Pi in it
   first. Line the HAT up with all 40 pins so that it covers the Pi, then press it down
   evenly.
3. Plug each probe into a socket marked **A0**, **A2**, **A4** or **A6**. The other
   sockets look the same but can't read a probe.
4. Switch the Pi on and open the settings:

   ```bash
   cd ~/smartgarden/smartgarden_pi
   nano config.json
   ```

   Use this `sensor` line. `channel` is the number printed at the socket: 0, 2, 4 or 6.

   ```json
   "sensor": { "type": "grove_hat", "channel": 0 }
   ```

5. Run `.venv/bin/python -m smartgarden check`. It should show a voltage and say "not
   calibrated yet".
6. **Calibrate it**, then push it into the soil, as in steps 7 and 8 of the ADS1115
   instructions below.

**"Grove Base Hat not answering"?** Switch off and press the HAT down again. Then run
`i2cdetect -a -y 1`, which should show `04` or `08`. The `-a` matters: without it, `04`
is never shown.

### Wired sensor (capacitive probe and ADS1115 board)

The Pi can't read these probes directly. The small ADS1115 board sits between them and
reads up to four probes.

1. **Solder the pins** to the ADS1115 if they came loose in the bag. Pins that are only
   pushed in give bad readings. If you don't solder, buy a board with the pins fitted.
2. **Seal the probe.** Brush clear nail varnish on its cut edges, and cover the
   electronics at the top with varnish or heat-shrink. Let it dry. Don't cover the plug.
3. **Switch the Pi off and unplug it**, then connect the wires. Pin 1 is the inner pin at
   the corner nearest the microSD card.

   | From | To |
   |---|---|
   | ADS1115 VDD | Pi pin 1 (3.3 V) |
   | ADS1115 GND | Pi pin 6 |
   | ADS1115 SDA | Pi pin 3 |
   | ADS1115 SCL | Pi pin 5 |
   | Probe VCC | Pi pin 17 (3.3 V) |
   | Probe GND | Pi pin 9 |
   | Probe AOUT | ADS1115 A0 (next probes: A1, A2, A3) |

   **Use 3.3 V, never 5 V.** Follow the labels on the boards, not the wire colours. The
   Pi has only two 3.3 V pins, so with two or more probes, join their VCC wires on a
   small breadboard and run one wire from there to pin 17.
4. Switch the Pi on and check that it can see the board. This should show `48`:

   ```bash
   i2cdetect -y 1
   ```

5. Open the settings with `nano config.json` and use this `sensor` line. `channel` 0
   means A0, 1 means A1, and so on:

   ```json
   "sensor": { "type": "ads1115", "channel": 0, "i2c_address": "0x48", "dry_volts": null, "wet_volts": null }
   ```

6. Run `.venv/bin/python -m smartgarden check`. It should show a voltage and say "not
   calibrated yet".
7. **Calibrate it** on the web page, under *Calibrate wired sensor*. Hold the clean, dry
   probe in the air and press *Set dry point*. Stand it in a glass of water up to its
   line, **not over the electronics**, wait 10 seconds and press *Set wet point*.
8. Push the probe into the soil up to its line.

Next, test the pump and switch on automatic watering with
[section 7 of the guide](smartgarden_pi/GUIDE.md#7-test-then-switch-on-automatic-watering).

## Gear list (Canada)

Prices are in Canadian dollars from December 2026, before tax and shipping. PiShop.ca
prices come from its own pages. The others come from search results, so **check the
price, stock and details before you order**. None of this gear has been tested with the
app yet.

Expect about **$200** for the first plant, plus the sensor, wire and a water tank.

### Everyone needs

| Part | Amazon.ca | Other Canadian stores |
|---|---|---|
| **Raspberry Pi 4 (2 GB)**. A Pi 5 also works | [Search](https://www.amazon.ca/s?k=raspberry+pi+4+2gb) | [PiShop.ca, $96.25](https://www.pishop.ca/product/raspberry-pi-4-model-b-2gb/) or [Pi 5 2 GB, $110.50](https://www.pishop.ca/product/raspberry-pi-5-2gb/) |
| **Power supply for the Pi** | [Search](https://www.amazon.ca/s?k=raspberry+pi+official+usb-c+power+supply) | PiShop.ca: [15 W for Pi 4, $11.95](https://www.pishop.ca/product/raspberry-pi-15w-power-supply-us-white/) or [27 W for Pi 5, $16.95](https://www.pishop.ca/product/raspberry-pi-27w-usb-c-power-supply-white-us/) |
| **microSD card, 32 GB** | [Search](https://www.amazon.ca/s?k=sandisk+ultra+32gb+microsd) | [PiShop.ca, $27.95](https://www.pishop.ca/product/class-10-microsd-card-32-gb-blank/) |
| **USB relay, LCUS-1 with CH340 chip**, one per pump. "HID" or "driverless" boards won't work | [With 2 m extension cable, about $16](https://www.amazon.ca/dp/B09F3KKJHH) or [relay only, about $18](https://www.amazon.ca/dp/B07RX7DKHW) | None found |
| **USB-A extension cable**, if your relay has none | [Two 1 ft cables, about $10](https://www.amazon.ca/dp/B0F8NQ6W6L) | [PiShop.ca, 1 ft, $0.91](https://www.pishop.ca/product/usb-2-0-extension-cable-a-male-to-a-female-1ft/) |
| **USB water pump, 5 V**, one per plant | [DaToo with 1 m tube, about $16](https://www.amazon.ca/dp/B0DL2WQVRK) | [Walmart.ca, about $11](https://www.walmart.ca/en/ip/dc-5v-usb-mini-submersible-water-pump-with-tubing-for-pet-fountain-aquarium-fish-tank-pond-fountain-hydroponics/PRD41NLBZTB4YW2) |
| **USB-A screw-terminal adapters**, one male and one female | [Two of each, about $15](https://www.amazon.ca/dp/B07SGQ44F5) | None found |
| **USB charger, 5 V, 2 A or more**, only for the pumps. Look for a CSA, cUL or cETL mark | [About $12](https://www.amazon.ca/dp/B0FFYQMKV8) | [Best Buy Canada](https://www.bestbuy.ca/en-ca/product/5v-2a-usb-wall-charger-adapter-with-us-eu-uk-au-international-block-cube-plug/19482378) |
| **Wire, 22 AWG**, a short piece | [Search](https://www.amazon.ca/s?k=22+awg+stranded+hook+up+wire) | [Canada Robotix](https://www.canadarobotix.com/products/2411) |
| **Water tank with a lid** | Any food container | Holds only as much water as you would accept on the floor |

### Bluetooth sensor: one per plant

| Part | Where | Before you buy |
|---|---|---|
| **HHCC Flower Care / Mi Flora** | [Walmart.ca](https://www.walmart.ca/en/ip/AIDM-Xiaomi-mijia-HHCC-Flower-care-Mi-Flora-Monitor-Digital-Plants-Grass-Soil/PRD6B8VX2YG1ESI) | Closest match found in Canada. Ask the seller if it is model **HHCCJCY01** |
| HHCC Flower Monitor, green | [Amazon.ca](https://www.amazon.ca/dp/B08NJRR54Y) | **Not the black one**, which has no app support. One of the colours showed as unavailable |
| 4-in-1 plant monitor | [Amazon.ca](https://www.amazon.ca/dp/B0DZ6NHQMW) | Buy only if the listing names Flower Care, Mi Home or HHCCJCY01 |
| Flower Care, shipped from abroad | [AliExpress, about $28 USD](https://www.aliexpress.us/item/3256807200278522.html) | Confirm the model. Slower, and duty may apply |

Buy one, check that `scan` finds it, then buy the rest. The guide
[compares more sensors](smartgarden_pi/GUIDE.md#bluetooth-sensors-compared), including
ones that don't work.

### Wired sensor, no soldering (Grove)

| Part | Where | Before you buy |
|---|---|---|
| **Seeed Grove Base Hat for Raspberry Pi** (103030275), one for up to four probes | [RobotShop Canada, about $14](https://ca.robotshop.com/products/grove-base-hat-raspberry-pi) | Not the "Pi Zero" version, and not the GrovePi+, which the app can't read. An [Amazon.ca listing](https://www.amazon.ca/dp/B07KC8Y86C) showed about $96. Seeed doesn't list the Pi 5, but one retailer does |
| **Grove Capacitive Moisture Sensor** (101020614), one per plant | [RobotShop Canada](https://ca.robotshop.com/products/grove-capacitive-moisture-sensor-corrosion-resistant) or [Mouser.ca](https://www.mouser.ca/ProductDetail/Seeed-Studio/101020614), about $9 | Check that it comes with a Grove cable |

### Wired sensor with an ADS1115

| Part | Amazon.ca | Other Canadian stores |
|---|---|---|
| **Capacitive soil probe**, one per plant | [Gikfun, pack of 2, about $14](https://www.amazon.ca/dp/B07H3P1NRM) | DFRobot SEN0193: [DigiKey.ca](https://www.digikey.ca/en/products/detail/dfrobot/SEN0193/6588605) or [RobotShop](https://www.robotshop.com/products/gravity-moisture-sensor-corrosion-resistant) |
| **ADS1115 board**, one for up to four probes | [Pack of 3](https://www.amazon.ca/dp/B0FYHKZSB1) | [Universal-Solder, about $4](https://www.universal-solder.ca/product/ads1115-4-channel-16-bit-adc-i2c/) or [Canada Robotix (Adafruit), about $14](https://www.canadarobotix.com/products/1111) |
| **Female-to-female jumper wires** | [Search](https://www.amazon.ca/s?k=female+to+female+jumper+wires) | [PiShop.ca, 20 wires, $2.75](https://www.pishop.ca/product/female-to-female-jumper-cable-x-20-15cm-6/) |
| Small breadboard, plus male-to-male and male-to-female jumper wires, for two or more probes | [Search](https://www.amazon.ca/s?k=mini+breadboard+jumper+wires+kit) | [PiShop.ca jumper wires](https://www.pishop.ca/product-category/prototyping/jumper-wires-clips/) |

### Optional

| Part | Amazon.ca | Other Canadian stores |
|---|---|---|
| Peristaltic pump, for small exact doses | [6 V, said to work on 5 V, about $10](https://www.amazon.ca/dp/B0HFNDFP8C) | [RobotShop, 6 V, about $23](https://ca.robotshop.com/products/6v-peristaltic-liquid-pump-with-silicone-tubing), showed as restocking |
| 1N4007 diode, needed with a peristaltic pump | [Search](https://www.amazon.ca/s?k=1n4007) | [Lee's Electronic](https://leeselectronic.com/en/category/2527-1n4xxx-diodes) |
| Screws for the [printed cases](hardware/README.md): M3 x 10 mm and M2.5 x 6 mm | [M3 x 10](https://www.amazon.ca/s?k=m3x10mm+screws), [M2.5 x 6](https://www.amazon.ca/s?k=m2.5x6mm+screws) | [PiShop.ca M2.5 sets](https://www.pishop.ca/product-category/raspberry-pi/raspberry-pi-accessories/standoffs/) |

## Printed cases

3D-printable cases for the Pi, relay and sensor board are in
[`hardware`](hardware/README.md), as STL files and editable OpenSCAD source.

## Origin

This project started as a fork of
[SDL_Pi_SmartGarden3](https://github.com/switchdoclabs/SDL_Pi_SmartGarden3) by
SwitchDoc Labs. It has since been written from scratch and no longer includes their
code. It is not affiliated with or supported by SwitchDoc Labs.

## License

[Apache License 2.0](LICENSE)

## Contributing

Suggestions are welcome as issues or pull requests. Only the owner can merge changes.

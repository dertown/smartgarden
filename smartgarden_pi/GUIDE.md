# SmartGarden Pi: build and setup guide

A Raspberry Pi reads soil moisture from a Bluetooth or wired sensor and waters
each plant with a USB pump. You control it from a web page on your phone or
computer.

- [1. How it fits together](#1-how-it-fits-together)
- [2. What to buy](#2-what-to-buy)
- [3. Connect the pump](#3-connect-the-pump)
- [4. Connect a sensor](#4-connect-a-sensor)
- [5. Install the app](#5-install-the-app)
- [6. Enter your hardware](#6-enter-your-hardware)
- [7. Test, then switch on automatic watering](#7-test-then-switch-on-automatic-watering)
- [8. How it decides to water](#8-how-it-decides-to-water)
- [9. Problems and fixes](#9-problems-and-fixes)
- [10. What changed from SmartGarden3](#10-what-changed-from-smartgarden3)

**Status:** the app has been tested with simulated plants, and its relay commands
were checked over a simulated serial port on Linux. It has not been run on a real
Pi with real sensors and pumps. Do every test in section 7 before you trust it.

## 1. How it fits together

```
 Bluetooth sensor  ~ ~ ~ ~ ~ ~>  +--------------+  USB   +-----------+
                                 | Raspberry Pi |------->| USB relay |
 Wired sensor -> ADS1115 ------->+--------------+        +-----------+
                                                          | switches 5 V
 USB charger (5 V) ---------------------------------------+--> USB pump --> plant
```

The relay is an electric switch that the Pi controls over USB. The pump gets its
power from **its own USB charger**, not from the Pi. A Pi 5 limits all its USB
ports together to 600 mA unless it has a 5 V / 5 A supply [1], and one pump can
need that much.

## 2. What to buy

Prices are what search results showed in December 2026. Amazon pages could not be
opened directly, so check the price and details before you order. For links to Canadian
stores, see the [gear list](../README.md#gear-list-canada).

### Sensor: about your links

| Your link | What it is | Works? |
|---|---|---|
| First link (B0DZ6NHQMW) | A 4-in-1 plant monitor (moisture, light, fertility, temperature). Probably Bluetooth, but the text I could see doesn't say | **Yes**, if it is a Flower Care type (see below) |
| The text you pasted with it: "One-Button... 3-Color Light Indicator" | A **different product**. It shows a red, orange or green light and sends nothing | **No**. The Pi cannot read it |
| Second link (Gikfun B07H3P1NRM) | Two wired capacitive probes, 3.3-5.5 V, 0-3 V output | **Yes**, with an ADS1115 board |

**Before buying the first one**, check that the listing mentions **Flower
Care**, **Mi Flora** or **HHCCJCY01**. Other listings with the same title name
the Flower Care and Mi Home apps, but I could not confirm the app for your exact
listing. The app supports:

| Sensor | `type` in the settings |
|---|---|
| Flower Care / Mi Flora (HHCCJCY01) | `flowercare` |
| Newer HHCC model (HHCCJCY10) | `flowercare_passive` |
| Any unencrypted BTHome v2 soil sensor, such as b-parasite | `bthome` |
| Capacitive probe + ADS1115 | `ads1115` |
| Grove capacitive probe + Grove Base Hat | `grove_hat` |

Other Bluetooth soil sensors that only work with their own phone app will not work.

**Which to choose:** Bluetooth is easiest, with no wiring and its own battery.
The wired probes don't need batteries and suit many pots close together, but you must
connect seven wires and calibrate them. The Pi has no analog input, so they also
need an **ADS1115** board or a **Grove Base Hat**. Each reads up to four probes. The
Grove parts plug together, with no soldering (section 4.3).

### Bluetooth sensors compared

**Best choice: Xiaomi Flower Care / Mi Flora, model HHCCJCY01**, about $20-28 USD.
It measures moisture, light, temperature and fertility, and the Pi can read it
without the phone app or an account. It is getting harder to find [8], so order one,
test it with the Pi, then buy the rest.

What matters most is whether the Pi can read the sensor. Most cheap "Bluetooth" soil
meters talk only to their own phone app.

Prices are from pages and search results in November-December 2026, in the currency
shown and without shipping or duties. I could not see a Canadian price for any of the
sensors that work. "Should work" means the app supports the format but has not been
tested with that sensor.

**Should work with this app**

| Sensor | Where | Price | `type` | Notes |
|---|---|---|---|---|
| **Flower Care HHCCJCY01** (best) | [AliExpress, "for Xiaomi Mijia App"](https://www.aliexpress.us/item/3256807200278522.html) | $28.21 USD | `flowercare` | Confirm the model with the seller |
| Same | Amazon, other sellers [8] | about $27 USD | `flowercare` | CR2032 battery, about a year claimed; range about 6 m |
| Same, European version | [Amazon.nl](https://www.amazon.nl/-/en/Flower-Care-Real-time-fertility-temperature/dp/B01MUDQD8I) | EUR 26.95 | `flowercare` | Check that it ships to Canada |
| Same, sold as VegTrug | [CloudFree](https://cloudfree.shop/products/xiaomi-mi-flora-vegtrug) | $27.00 USD | `flowercare` | **Sold out** when checked |
| HHCC Flora Monitor (probably the same) | [AliExpress](https://www.aliexpress.us/item/3256805069751697.html) | $19.78 USD | `flowercare` or `flowercare_passive` | Ask for the model number. HHCCJCY01 or HHCCJCY10 is fine |
| 4-in-1 plant monitor (your link) | [Amazon.ca](https://www.amazon.ca/dp/B0DZ6NHQMW) | not shown | probably `flowercare` | Buy only if it names Flower Care, Mi Home or HHCCJCY01 |
| HHCCJCY10, usually pink | AliExpress [9] | about $20 USD in 2023 | `flowercare_passive` | Newer model for the Tuya app. Few sellers left |
| b-parasite, ready-made | [Plant Ranger](https://shop.plantranger.com/products/bparasite-200) | $23.85 USD | `bthome` | Get the **BTHome v2** version, unencrypted. It was sold out in search results |
| b-parasite, made to order | [Project page](https://github.com/rbaron/b-parasite) | about $20 USD each for ten [10] | `bthome` | Open source, battery may last over two years. For experienced makers |

**Will not work with this app**

| Sensor | Price | Why not |
|---|---|---|
| [Tuya / Smart Life Bluetooth soil sensors](https://www.amazon.ca/bluetooth-moisture-sensor/s?k=bluetooth+moisture+sensor) | $14-26 CAD | Encrypted. Reading them needs a key from a Tuya cloud account [11] |
| Szbshbre Bluetooth soil sensor | $26.98 CAD | Phone app only |
| RainPoint Bluetooth soil sensor | $27.18 CAD | Phone app only, as far as I could find |
| Govee Bluetooth soil sensor | about $15 USD | Made for the Govee Home app |
| FYTA Beam | about $50 USD | Uses FYTA's own service |
| Willow | $45 USD plus hub, or $60 starter pack | Needs its own hub and cloud |
| Flora Pod | $44 USD | No open way to read it found |
| b-parasite sold as "Zigbee" ([Tindie](https://www.tindie.com/products/intail/b-parasite-zigbee-soil-moisture-sensor/)) | $29.00 | Zigbee software, not Bluetooth. Sold out |
| Parrot Flower Power | used only | Discontinued |
| One-button meter with coloured lights | varies | Sends no data at all |

**Other kinds of wireless sensor.** These need extra hardware and are not supported
by this app today:

| Sensor | Price | Needs |
|---|---|---|
| ThirdReality Soil Sensor Gen2 | $19.99 USD | Zigbee USB stick |
| Ecowitt WH51 | $17.99 USD, plus a gateway from $19.99 USD | Ecowitt gateway. Good range for outdoor beds |

**Which one for you?**

- One to five indoor pots in the Pi's room: Flower Care HHCCJCY01.
- Many pots close together: the wired Gikfun probes. One ADS1115 reads four.
- Flower Care is for indoor use. Don't leave it out in the rain.

When a sensor arrives, run the `scan` command from section 6. If the sensor is in the
list, the `type` beside it is what to put in `config.json`.

### Pump: recommendations

| | Pump | Flow and lift | Power | Best for |
|---|---|---|---|---|
| **Best for most people** | DaToo 5 V USB submersible, about $16 CAD, 1 m tube included ([Amazon.ca](https://www.amazon.ca/dp/B0DL2WQVRK)) [2] | up to 190 L/h, **60 cm lift** | 3 W (0.6 A), USB plug | Medium and large pots, tank on the floor or same shelf |
| **Best for small pots** | Adafruit 3910 peristaltic, $24.95 USD ([Adafruit](https://www.adafruit.com/product/3910)) [3] | up to 100 mL/min | 5-6 V, 0.5 A, bare wires | Small doses, succulents, tank above the plant |
| **Cheapest** | Generic 5 V USB submersible, about $5-12 CAD at Walmart.ca or Amazon.ca | varies, often about 150 L/h and 50 cm | about 0.5-1 A | Trying it out; buy a spare |

How to choose:

- **Lift** is the height from the water surface to the top of the tube. Flow falls
  to zero at the maximum lift, so plan to use at most half of it.
- **Submersible pumps are fast.** 190 L/h is about 50 mL every second, so 3 seconds
  can be more than half a cup. Use the flow knob on its lowest setting for small pots.
- **Peristaltic pumps are slow and exact**, about 1.7 mL per second. They pull water
  up by themselves, never touch the water, and block the tube when stopped.
- Avoid pumps with a touch button or a built-in timer. They may not start by
  themselves when the relay turns the power on.

### Full shopping list

| Part | Notes |
|---|---|
| Raspberry Pi 3B+, 4, 5 or Zero 2 W | Needs Bluetooth. The Zero 2 W needs a USB adapter for the relay |
| Official power supply and 16 GB+ microSD card | |
| Sensor, one per plant | See above |
| **LCUS-1 USB relay, "CH340"** | One per pump, about $18 CAD ([Amazon.ca](https://www.amazon.ca/dp/B07RX7DKHW)) [4]. LCUS-2 and larger boards also work. Boards described as "HID" or "driverless" use different commands and **will not work** |
| USB pump, one per plant | See above |
| 5 V USB charger, 2 A or more | Only for the pumps |
| USB-A **male** to screw terminal adapter | Plugs into the charger |
| USB-A **female** to screw terminal adapter | The pump plugs into this |
| Short pieces of wire, 22 AWG or thicker | |
| Tank with a lid | Holds only as much water as you would accept on the floor |
| *Wired sensor only:* ADS1115 board and female jumper wires | |
| *Adafruit pump only:* 1N4007 diode | |

### Printed cases (optional)

The [`hardware`](../hardware/README.md) folder has 3D-printable cases for the Pi 3B+, 4
and 5, the relay with the pump socket, and the ADS1115 board, with print and assembly
instructions. They are not waterproof.

## 3. Connect the pump

> **Water and electricity.** Use only 5 V USB power on this project. Keep the Pi,
> relay and charger above the highest water level and away from drips. Let each
> cable hang in a low loop before it reaches a socket, so drips fall off. Use a
> GFCI-protected outlet. Never run house current through this relay.

### 3.1 USB pump through a USB relay (recommended)

Do this with everything unplugged.

```
 5 V USB charger                    LCUS-1 USB relay ---USB---> Raspberry Pi
 +----------------+                +------------------+
 | male adapter   |                |                  |
 |           V+ --|----- red ------| COM              |      female adapter
 |                |                | NO --------------|-- red --> V+  +------+
 |                |                | NC  (leave empty)|               | pump |
 |          GND --|----- black ----------------------------------> GND| plug |
 +----------------+                                                   +------+
```

1. Wire **V+** on the male adapter to **COM** on the relay.
2. Wire **NO** (normally open) on the relay to **V+** on the female adapter.
3. Wire **GND** on the male adapter to **GND** on the female adapter.
4. Leave **NC** and the adapters' D+ and D- terminals empty.
5. Plug the pump into the female adapter and the relay into the Pi.
6. Plug the male adapter into the charger last. The pump must stay **off**.

NO matters: with it, the pump is off whenever the relay has no power.

For more pumps, use one relay channel per pump. The app runs only one pump at a
time, so one 2 A charger is enough.

### 3.2 Adafruit peristaltic pump

Wire it the same way, but join its two wires to **NO** and **GND** instead of
using the female adapter. Put the 1N4007 diode across the motor, with the striped
end on the NO (+) side. It protects the relay contacts. If water flows the wrong
way, swap the tubes rather than the wires.

### 3.3 No wiring: a USB hub that can switch its ports

Some USB hubs can cut the power to one port on command, so the pump just plugs in.
Few can do it, and some claim to but don't. Choose one from the
[uhubctl list](https://github.com/mvp/uhubctl#compatible-usb-hubs), and use a hub
with its own power supply. The Pi's own ports are not suitable: on a Pi 5, all
four switch together [5].

Install it with `sudo apt install uhubctl` and follow the "Linux USB permissions"
part of its page, so that it works without `sudo`. Then run `uhubctl` to see the
hub's location and use this as the pump:

```json
"pump": { "type": "uhubctl", "location": "1-1.4", "port": 2 }
```

Check that the pump really stops. If the app or Pi freezes, or the Pi loses power,
a hub may leave the port on. The relay is the safer choice.

### 3.4 Place the tank and tube

**Keep the tank lower than the pot.** If the water surface is higher than the end
of the tube, water can keep flowing after the pump stops (siphoning) until the tank
is empty. The app cannot detect or stop that.

- Keep the end of the tube above the soil, never buried or under water.
- If the tank must be higher, use the peristaltic pump.
- Keep a submersible pump fully under water. Running dry damages it.
- Put a saucer under the pot, and fix the tube so it cannot slip out.

## 4. Connect a sensor

### 4.1 Bluetooth

1. Pull out the battery tab and push the sensor into the soil up to its line, near
   the roots and away from where the water lands.
2. Close the phone app. The sensor accepts only one connection at a time.
3. Keep it within about 5-10 m of the Pi.

### 4.2 Wired (Gikfun probe and ADS1115)

Switch the Pi off first. Pin numbers count from the corner of the 40-pin header
nearest the microSD card: pin 1 is the inner one, pin 2 the outer one.

| From | To |
|---|---|
| ADS1115 VDD | Pi pin 1 (3.3 V) |
| ADS1115 GND | Pi pin 6 (GND) |
| ADS1115 SDA | Pi pin 3 |
| ADS1115 SCL | Pi pin 5 |
| Probe VCC | Pi pin 17 (3.3 V) |
| Probe GND | Pi pin 9 (GND) |
| Probe AOUT | ADS1115 A0 (next probes: A1, A2, A3) |

- The Pi has only two 3.3 V pins. With two or more probes, join their VCC wires on a
  small breadboard and run one wire from there to pin 17.
- Use **3.3 V, not 5 V**. With 5 V you could damage the ADS1115 and the Pi.
- Follow the labels on the probe, not the wire colours.
- Only the part of the probe **below the line** may get wet. Seal the edges and the
  electronics above the line with clear nail varnish or heat-shrink.
- Keep the cable under about 1 m. For longer distances, use Bluetooth.

### 4.3 Wired, no soldering (Grove Base Hat)

The Seeed Grove Base Hat presses onto the Pi's 40 pins and has plug-in sockets. Switch
the Pi off, press the HAT on, and plug each Grove capacitive probe into socket **A0**,
**A2**, **A4** or **A6**. Seal the probe as in section 4.2. The
[README](../README.md#wired-sensor-with-a-grove-base-hat-no-soldering) has each step.

- Use the HAT for the full-size Pi, not the GrovePi+. That is a different 5 V board.
- A Zero 2 W needs the version with its pins already fitted.
- The HAT covers the Pi's processor. Don't fit a tall cooler under it.
- This was tested with a simulated HAT only, using the commands in Seeed's own driver.

## 5. Install the app

1. Use [Raspberry Pi Imager](https://www.raspberrypi.com/software/) to write
   **Raspberry Pi OS (64-bit)**, Bookworm or newer. In its settings, set a user name
   and password, your Wi-Fi, and turn on SSH.
2. Start the Pi and wait two minutes.
3. On your Windows PC, open PowerShell in the folder that contains `smartgarden_pi`
   and copy it over. Replace `pi` and `raspberrypi` if you chose other names.

   ```powershell
   scp -r smartgarden_pi pi@raspberrypi.local:
   ```

   ```powershell
   ssh pi@raspberrypi.local
   ```

4. On the Pi, run the installer, then restart:

   ```bash
   cd ~/smartgarden_pi
   bash install.sh
   sudo reboot
   ```

To see the app without any hardware, run `.venv/bin/python -m smartgarden demo` on
the Pi's own desktop and open `http://127.0.0.1:8080`.

## 6. Enter your hardware

Connect to the Pi again with `ssh`, then look for your devices:

```bash
cd ~/smartgarden_pi
.venv/bin/python -m smartgarden scan
```

This prints the address and type of each Bluetooth sensor, and the name of each USB
relay. Then open the settings:

```bash
nano config.json
```

The file starts with two example plants. Delete the one you don't need, along with
the comma between them. Each plant is called a zone:

```json
{
  "id": "basil",
  "name": "Basil",
  "auto": false,
  "dry_below": 30,
  "pump_seconds": 3,
  "soak_minutes": 60,
  "max_seconds_per_day": 15,
  "sensor": { "type": "flowercare", "address": "C4:7C:8D:12:34:56" },
  "pump": { "type": "usb_relay", "port": "/dev/ttyUSB0", "channel": 1 }
}
```

For a wired sensor, use this instead. `channel` 0-3 means A0-A3, and the app fills
in the two voltages when you calibrate:

```json
"sensor": { "type": "ads1115", "channel": 0, "i2c_address": "0x48", "dry_volts": null, "wet_volts": null }
```

For a Grove Base Hat, `channel` is the number printed at the socket: 0, 2, 4 or 6. The
app finds the HAT's address (0x04 or 0x08) by itself:

```json
"sensor": { "type": "grove_hat", "channel": 0 }
```

| Setting | Meaning |
|---|---|
| `id` | Short name: small letters, numbers, `-` and `_` |
| `auto` | `true` waters automatically. Leave it `false` until section 7 is done |
| `dry_below` | Water when moisture is below this percentage |
| `pump_seconds` | Length of one watering, 60 at most |
| `soak_minutes` | Shortest time between two automatic waterings |
| `max_seconds_per_day` | No automatic watering past this total in any 24 hours |
| `poll_minutes` | (top of the file) How often to read the sensors |
| `web.password` | (top of the file) Password for the web page. The installer made a random one |

**With several LCUS-1 boards**, use the long `/dev/serial/by-path/...` names that
`scan` shows. `ttyUSB0` and `ttyUSB1` can swap after a restart and water the wrong
plant. Always plug each board into the same USB port.

## 7. Test, then switch on automatic watering

Put the end of the tube **in a measuring cup**, not in the pot.

1. **Read the sensors.** A wired sensor says "not calibrated yet" at this point,
   but should show a voltage.

   ```bash
   .venv/bin/python -m smartgarden check
   ```

2. **Run the pump for 2 seconds.** Use your own zone `id`.

   ```bash
   .venv/bin/python -m smartgarden pump basil 2
   ```

   It must start, then stop. If it runs when it should be off, unplug the charger
   and move the wire from NC to NO. One buyer also reported a board whose on and off
   were reversed.

3. **Measure the dose.** Divide the water in the cup by the seconds. Choose
   `pump_seconds` for a small dose: about 50 mL for a small pot or 150 mL for a large
   one. Several small doses are safer than one big one.

4. **Test the failure.** Put the tube in a bucket. Run the pump for 20 seconds and
   pull the relay's USB plug out of the Pi while it runs. The pump must stop at once.

5. **Start the app**, now and at every boot:

   ```bash
   sudo systemctl enable --now smartgarden
   ```

6. **Open the page** at `http://raspberrypi.local:8080` from a device on the same
   Wi-Fi. Any user name works; the password is `web.password` in `config.json`.

7. **Wired sensor only: calibrate.** Open *Calibrate wired sensor*. Hold the clean,
   dry probe in the air and press *Set dry point*. Put it in a glass of water up to
   its line, wait 10 seconds, and press *Set wet point*. Put it back in the soil.

8. **Find your `dry_below` value.** Watch the plant for a few days and note the
   reading when it needs water. Percentages differ between sensors and soils, so use
   your own number. Rough starting points: succulents 15, most houseplants 30,
   thirsty herbs 40.

9. Put the tube in the pot. Open *Settings*, tick *Water automatically* and save.
   **Stay nearby for the first few waterings**, and don't leave on a trip until it
   has run well for two weeks.

Stop the app before using the `pump` or `check` commands again, or before editing
`config.json` by hand:

```bash
sudo systemctl stop smartgarden
```

### Recommended: restart a frozen Pi

If the whole Pi freezes during a watering, the relay stays on. This makes the Pi's
hardware restart it after 15 seconds, and the app switches all pumps off when it
starts:

```bash
sudo mkdir -p /etc/systemd/system.conf.d
printf '[Manager]\nRuntimeWatchdogSec=15\n' | sudo tee /etc/systemd/system.conf.d/watchdog.conf
sudo reboot
```

## 8. How it decides to water

Every `poll_minutes` the app reads each sensor. It waters only if **all** of these
are true:

- it has just received a believable reading (it never uses an old one)
- the moisture is below `dry_below`
- the last watering was at least `soak_minutes` ago
- the 24-hour limit would not be passed
- the zone has no fault

It also protects against common failures:

| If this happens | The app does this |
|---|---|
| Sensor silent, unplugged or showing nonsense | Doesn't water, and shows the problem |
| Three automatic waterings in a row don't raise moisture (empty tank, loose tube, sensor out of the soil) | Stops that zone until you press *Clear fault* |
| App stops or crashes | Switches all pumps off, then restarts after a crash |
| Relay doesn't accept "off" | Shows a red warning, keeps trying, and blocks that zone |
| Any request for a long run | Stops after 60 seconds, always |

*Water now* ignores the moisture, soak time and 24-hour limit, but its seconds count
toward that limit.

**It cannot detect** a siphon, a leak, a relay whose contacts have stuck together, or
a tube pointing at the floor. A tank that holds only a safe amount of water is your
last protection.

**Internet:** don't open port 8080 on your router. The page isn't encrypted. To reach
it from outside, use a VPN such as Tailscale.

## 9. Problems and fixes

See what the app is doing with `journalctl -u smartgarden -f`.

| Problem | Try this |
|---|---|
| Bluetooth sensor not found | Close the phone app, move the Pi closer, replace the CR2032 battery. Check `bluetoothctl show` says "Powered: yes" |
| `scan` doesn't show the relay | Try another USB port. If `lsusb` shows `1a86:7523` but there is no port, remove a program that takes it over: `sudo apt remove brltty` |
| "Permission denied" for `/dev/ttyUSB0` or I2C | Restart the Pi once after installing |
| "ADS1115 not answering" | Run `i2cdetect -y 1`. It should show `48`. If not, check SDA, SCL and power |
| "Grove Base Hat not answering" | Switch off and press the HAT down again. Run `i2cdetect -a -y 1`. It should show `04` or `08` |
| "far outside the calibration" | A loose wire, or the wrong channel. Otherwise calibrate again |
| Wired readings barely change | Some cheap probes have a timer chip that doesn't work at 3.3 V. Try the second probe in the pack |
| Relay clicks but the pump doesn't run | Check that COM and NO are used. Plug the pump straight into the charger |
| Pi restarts when the pump starts | The pump is powered from the Pi. Use a separate charger |
| Water keeps flowing after the pump stops | Siphon. Lower the tank (section 3.4) |
| Web page doesn't open | Use the Pi's address from `hostname -I`, for example `http://192.168.1.50:8080` |

Your data is in `garden.db` and your settings are in `config.json`. Copy both to back
them up.

## 10. What changed from SmartGarden3

This is a separate, smaller app, and the two don't share code or data. The original
is at [SDL_Pi_SmartGarden3](https://github.com/switchdoclabs/SDL_Pi_SmartGarden3). I didn't build on the original because:

- It **can't control a pump by itself**. It exits unless it finds SwitchDoc Labs'
  wireless extender boards, which read the sensors and switch the valves.
- It depends on libraries that have since changed or been replaced, such as
  `picamera`, `hcitool` and older versions of Dash and paho-mqtt.
- It needs a MariaDB server, an MQTT broker and three programs running at once.

Problems found in the original, if you still use it:

| Where | Problem |
|---|---|
| `Valves.py`, `getMoistureReading` | Uses the last moisture reading however old it is. If a sensor dies while the soil is dry, it can water every 15 minutes with no daily limit |
| `AccessValves.py`, `turnOnTimedValveWithDiff` | After an extender restarts, runs the valve for the time already **passed**, not the time remaining |
| `dash_app/index.py` | Anyone on the network can open the dashboard and water plants without a password |
| `config.py` and most database code | Uses the database `root` account, with `password` as the default password |
| Database code | Builds SQL from text received over MQTT, so a bad message can change the database |

Not included here: camera and time-lapse, hydroponics and pH, infrared, email and
text alerts, and timed watering without a sensor.

### For developers

```bash
.venv/bin/pip install pytest
.venv/bin/python -m pytest
```

## Sources

1. [Raspberry Pi: USB power delivery on Raspberry Pi 5](https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-009856-WP-1-USB%20Power%20delivery%20on%20Raspberry%20Pi%205.pdf)
2. [DaToo pump, Amazon.ca](https://www.amazon.ca/DaToo-Submersible-Adjustment-Function-Hydroponics/dp/B0DL2WQVRK) (from search results)
3. [Adafruit 3910 peristaltic pump](https://www.adafruit.com/product/3910)
4. [LCUS-1 relay, Amazon.ca](https://www.amazon.ca/Intelligent-Control-Overcurrent-Protection-Freewheel/dp/B07RX7DKHW) (from search results)
5. [uhubctl](https://github.com/mvp/uhubctl)
6. Sensor listings: [4-in-1 monitor](https://www.amazon.ca/Indicator-Intelligent-Automatically-Fertility-Temperature/dp/B0DZ6NHQMW), [one-button meter](https://www.amazon.com/Moisture-Indicator-Houseplants-Succulents-One-Button/dp/B0GV988WDC), [Gikfun probe](https://www.amazon.com/-/es/Gikfun-EK1940-capacitivo-resistente-corrosi%C3%B3n/dp/B07H3P1NRM) (from search results)
7. Data formats: [miflora](https://github.com/basnijholt/miflora), [ble_monitor](https://github.com/custom-components/ble_monitor), [BTHome](https://bthome.io/format/)
8. [PlantSense: Smart plant sensors compared, November 2026](https://myplantsense.com/blog/smart-plant-sensors-compared) (sells a competing sensor) and [Botanical Legacy: Plant sensors](https://botanicallegacy.com/sensors). Also the source for Willow, Flora Pod, ThirdReality and Ecowitt prices
9. [SmartHomeScene: HHCCJCY10 review, 2023](https://smarthomescene.com/reviews/xiaomi-miflora-plant-sensor-tuya-version-hhccjcy10-review/)
10. [Ordering b-parasite boards, 2026](https://smarthome-aber-sicher.de/en/blog/2026/09/24/b-parasite-bodenfeuchtesensor/) (from search results)
11. [Tuya Bluetooth integration notes](https://github.com/PlusPlus-ua/ha_tuya_ble)
12. Govee and FYTA prices: [Brainstamped sensor guide, 2026](https://brainstamped.com/food-growing/guides/best-smart-plant-garden-sensors-soil-moisture-2026/) (from search results)
13. Grove Base Hat: [Seeed documentation](https://wiki.seeedstudio.com/Grove_Base_Hat_for_Raspberry_Pi/) and [Seeed's driver](https://github.com/Seeed-Studio/grove.py/blob/master/grove/adc.py)

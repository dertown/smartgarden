# SmartGarden Pi

A Raspberry Pi app that reads soil moisture and waters your plants with USB pumps.
You control it from a web page on your phone or computer.

- Reads Bluetooth soil sensors (Xiaomi Flower Care, BTHome) or wired capacitive probes
- Switches USB water pumps through a USB relay
- Shows moisture charts, with watering by hand or automatic
- Limits watering per run and per day, and stops if watering isn't working

**Status:** tested with simulated hardware only. Follow the tests in the guide before
you rely on it.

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

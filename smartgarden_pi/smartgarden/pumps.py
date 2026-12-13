"""USB pump outputs. Each pump has on() and off(), which raise PumpError on failure."""

import glob
import os
import subprocess
import time

from . import simulation


class PumpError(Exception):
    pass


def relay_frame(channel, on):
    """Command for LCUS-type CH340 relay boards: A0, channel, state, checksum."""
    frame = [0xA0, channel, 1 if on else 0]
    return bytes(frame + [sum(frame) & 0xFF])


class UsbRelayPump:
    """A pump switched by an LCUS-1/2/4/8 USB relay board (CH340 serial chip)."""

    def __init__(self, port, channel=1):
        self.port = port
        self.channel = channel

    def _send(self, on):
        import serial

        try:
            # Opened each time so that unplugging and replugging the board is harmless.
            with serial.Serial(self.port, 9600, timeout=1, write_timeout=2) as link:
                link.write(relay_frame(self.channel, on))
                link.flush()
                time.sleep(0.05)
        except (OSError, ValueError) as error:  # SerialException is an OSError
            raise PumpError(f"USB relay on {self.port}: {error}")

    def on(self):
        self._send(True)

    def off(self):
        self._send(False)


class UhubctlPump:
    """A USB pump plugged into a hub that can really cut power to one port."""

    def __init__(self, location, port):
        self.location = str(location)
        self.port = port

    def _run(self, action):
        command = ["uhubctl", "-l", self.location, "-p", str(self.port), "-a", action]
        try:
            subprocess.run(command, check=True, timeout=15, capture_output=True, text=True)
        except FileNotFoundError:
            raise PumpError("uhubctl is not installed")
        except subprocess.TimeoutExpired:
            raise PumpError("uhubctl did not finish")
        except subprocess.CalledProcessError as error:
            raise PumpError(f"uhubctl: {(error.stderr or error.stdout or '').strip()[:200]}")

    def on(self):
        self._run("on")

    def off(self):
        self._run("off")


class SimulatedPump:
    def __init__(self, zone_id):
        self.zone_id = zone_id

    def on(self):
        simulation.soil(self.zone_id).set_pump(True)

    def off(self):
        simulation.soil(self.zone_id).set_pump(False)


def create_pump(zone):
    pump = zone["pump"]
    if pump["type"] == "usb_relay":
        return UsbRelayPump(pump["port"], pump["channel"])
    if pump["type"] == "uhubctl":
        return UhubctlPump(pump["location"], pump["port"])
    return SimulatedPump(zone["id"])


def list_relay_ports():
    """USB serial ports as (port, description), preferring names that survive a reboot."""
    from serial.tools import list_ports

    stable = {}
    for link in sorted(glob.glob("/dev/serial/by-path/*")):
        stable.setdefault(os.path.realpath(link), link)
    return [
        (stable.get(port.device, port.device), port.description)
        for port in list_ports.comports()
        if port.vid is not None
    ]

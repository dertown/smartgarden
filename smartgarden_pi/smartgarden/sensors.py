"""Soil sensors. Each read() returns a fresh Reading or raises SensorError.

A sensor never returns an old or guessed value: the controller waters only on
a reading it has just received.
"""

import asyncio
import statistics
import struct
import threading
import time
from dataclasses import dataclass
from typing import Optional

from . import simulation

FLOWERCARE_MODE = "00001a00-0000-1000-8000-00805f9b34fb"
FLOWERCARE_DATA = "00001a01-0000-1000-8000-00805f9b34fb"
FLOWERCARE_INFO = "00001a02-0000-1000-8000-00805f9b34fb"
HHCC_SERVICE = "0000fd50-0000-1000-8000-00805f9b34fb"
BTHOME_SERVICE = "0000fcd2-0000-1000-8000-00805f9b34fb"


class SensorError(Exception):
    pass


@dataclass
class Reading:
    moisture: float  # percent
    temperature: Optional[float] = None  # Celsius
    light: Optional[float] = None  # lux
    conductivity: Optional[float] = None  # uS/cm
    battery: Optional[float] = None  # percent

    def __post_init__(self):
        if not 0 <= self.moisture <= 100:  # also rejects NaN
            raise SensorError(f"impossible moisture value: {self.moisture}")


# ---------------------------------------------------------------- decoders


def decode_flowercare(data, battery=None, firmware="9"):
    """Decode the 16 bytes a Flower Care / Mi Flora returns over a connection."""
    if len(data) < 16:
        raise SensorError(f"Flower Care sent {len(data)} bytes, expected 16")
    # The sensor returns filler when it is not in live mode yet. Firmware before
    # 2.6.6 has no live mode, and its last bytes may be zero.
    filler = not any(data) or data[:4] == b"\xaa\xbb\xcc\xdd"
    if filler or (firmware >= "2.6.6" and not any(data[10:16])):
        raise SensorError("Flower Care returned no live data")
    temperature, light, moisture, conductivity = struct.unpack("<hxIBH", data[:10])
    return Reading(moisture, temperature / 10, light, conductivity, battery)


def decode_hhcc_passive(data):
    """Decode the broadcast of the newer HHCCJCY10 ("Tuya") plant sensor."""
    if len(data) != 9:
        raise SensorError(f"HHCC broadcast has {len(data)} bytes, expected 9")
    moisture, temperature = struct.unpack(">Bh", data[0:3])
    light = int.from_bytes(data[3:6], "big")
    battery, conductivity = struct.unpack(">BH", data[6:9])
    return Reading(moisture, temperature / 10, light, conductivity, battery)


# BTHome v2 object sizes, from https://bthome.io/format/
_BTHOME_SIZES = {
    **{i: 1 for i in (0x00, 0x01, 0x09, 0x0F, 0x10, 0x11, 0x2E, 0x2F, 0x3A, 0x46, 0x57, 0x58, 0x59, 0x60)},
    **{i: 1 for i in range(0x15, 0x2E)},
    **{i: 2 for i in (0x02, 0x03, 0x06, 0x07, 0x08, 0x0C, 0x0D, 0x0E, 0x12, 0x13, 0x14, 0x3D, 0x3F,
                      0x40, 0x41, 0x43, 0x44, 0x45, 0x47, 0x48, 0x49, 0x4A, 0x51, 0x52, 0x56,
                      0x5A, 0x5D, 0x5E, 0x5F, 0x61)},
    **{i: 3 for i in (0x04, 0x05, 0x0A, 0x0B, 0x42, 0x4B)},
    **{i: 4 for i in (0x3E, 0x4C, 0x4D, 0x4E, 0x4F, 0x50, 0x55, 0x5B, 0x5C)},
}
# object id -> (Reading field, factor, signed)
_BTHOME_FIELDS = {
    0x01: ("battery", 1, False),
    0x02: ("temperature", 0.01, True),
    0x45: ("temperature", 0.1, True),
    0x05: ("light", 0.01, False),
    0x14: ("moisture", 0.01, False),
    0x2F: ("moisture", 1, False),
    0x56: ("conductivity", 1, False),
}


def decode_bthome(data):
    """Decode an unencrypted BTHome v2 broadcast."""
    if not data:
        raise SensorError("empty BTHome broadcast")
    if data[0] >> 5 != 2:
        raise SensorError("not a BTHome v2 broadcast")
    if data[0] & 1:
        raise SensorError("this BTHome sensor is encrypted; turn encryption off in its settings")
    values = {}
    position = 1
    while position < len(data):
        object_id = data[position]
        size = _BTHOME_SIZES.get(object_id)
        raw = data[position + 1 : position + 1 + size] if size else b""
        if not size or len(raw) < size:
            break  # unknown or cut-off object: nothing after it can be trusted
        if object_id in _BTHOME_FIELDS:
            name, factor, signed = _BTHOME_FIELDS[object_id]
            values[name] = round(int.from_bytes(raw, "little", signed=signed) * factor, 2)
        position += 1 + size
    if "moisture" not in values:
        raise SensorError("BTHome broadcast has no moisture value")
    return Reading(**values)


def moisture_from_volts(volts, dry_volts, wet_volts):
    """Turn a capacitive probe's voltage into percent (dry = higher voltage)."""
    if dry_volts is None or wet_volts is None:
        raise SensorError("not calibrated yet: set the dry and wet points")
    if dry_volts - wet_volts < 0.2:
        raise SensorError("calibration is wrong: dry must be at least 0.2 V above wet")
    percent = (dry_volts - volts) / (dry_volts - wet_volts) * 100
    if not -25 <= percent <= 125:
        raise SensorError(f"{volts:.2f} V is far outside the calibration; check the wiring")
    return round(min(100.0, max(0.0, percent)), 1)


# ---------------------------------------------------------------- Bluetooth


def _run_ble(coroutine, timeout):
    async def limited():
        return await asyncio.wait_for(coroutine, timeout)

    try:
        return asyncio.run(limited())
    except SensorError:
        raise
    except (asyncio.TimeoutError, TimeoutError):
        raise SensorError("Bluetooth timed out")
    except Exception as error:  # bleak raises many backend-specific types
        raise SensorError(f"Bluetooth error: {error}")


class FlowerCareSensor:
    """Xiaomi Flower Care / Mi Flora (HHCCJCY01), read over a connection."""

    def __init__(self, address, attempts=3):
        self.address = address.upper()
        self.attempts = attempts

    def read(self):
        for attempt in range(self.attempts):
            try:
                return _run_ble(self._read(), 60)
            except SensorError as error:
                last = error
                if attempt + 1 < self.attempts:
                    time.sleep(2)
        raise last

    async def _read(self):
        from bleak import BleakClient, BleakScanner

        device = await BleakScanner.find_device_by_address(self.address, timeout=20)
        if device is None:
            raise SensorError(f"{self.address} not found; check battery and range, and close its phone app")
        async with BleakClient(device, timeout=20) as client:
            info = bytes(await client.read_gatt_char(FLOWERCARE_INFO))
            battery = info[0] if info and info[0] <= 100 else None
            firmware = info[2:].decode("ascii", "replace")
            if firmware >= "2.6.6":  # ask for live data
                await client.write_gatt_char(FLOWERCARE_MODE, b"\xa0\x1f", response=True)
                await asyncio.sleep(0.5)
            data = bytes(await client.read_gatt_char(FLOWERCARE_DATA))
            return decode_flowercare(data, battery, firmware)


class BroadcastSensor:
    """A sensor that broadcasts readings and needs no connection."""

    def __init__(self, address, service, decoder, listen_seconds=90):
        self.address = address.upper()
        self.service = service
        self.decoder = decoder
        self.listen_seconds = listen_seconds

    def read(self):
        return _run_ble(self._read(), self.listen_seconds + 15)

    async def _read(self):
        from bleak import BleakScanner

        found = asyncio.get_running_loop().create_future()
        problem = None

        def on_broadcast(device, advertisement):
            nonlocal problem
            data = advertisement.service_data.get(self.service)
            if device.address.upper() != self.address or data is None or found.done():
                return
            try:
                found.set_result(self.decoder(bytes(data)))
            except SensorError as error:
                problem = error

        async with BleakScanner(on_broadcast):
            try:
                return await asyncio.wait_for(found, self.listen_seconds)
            except (asyncio.TimeoutError, TimeoutError):
                raise problem or SensorError(f"nothing heard from {self.address} in {self.listen_seconds} s")


def scan(seconds=15):
    """Return nearby Bluetooth plant sensors as (address, name, sensor type)."""

    async def run():
        from bleak import BleakScanner

        results = []
        for device, adv in (await BleakScanner.discover(seconds, return_adv=True)).values():
            name = adv.local_name or device.name or ""
            if HHCC_SERVICE in adv.service_data:
                results.append((device.address, name, "flowercare_passive"))
            elif BTHOME_SERVICE in adv.service_data:
                results.append((device.address, name, "bthome"))
            elif name.lower().startswith(("flower care", "flower mate")):
                results.append((device.address, name, "flowercare"))
        return results

    return _run_ble(run(), seconds + 30)


# ---------------------------------------------------------------- wired


_i2c_lock = threading.Lock()  # one wired reading at a time


class ADS1115Sensor:
    """A capacitive probe read through an ADS1115 analog-to-digital board."""

    def __init__(self, channel, i2c_address, dry_volts, wet_volts, bus_number=1):
        self.channel = channel
        self.address = int(i2c_address, 16)
        self.dry_volts = dry_volts
        self.wet_volts = wet_volts
        self.bus_number = bus_number

    def read_volts(self, samples=7):
        try:
            from smbus2 import SMBus

            with _i2c_lock, SMBus(self.bus_number) as bus:
                return statistics.median(self._sample(bus) for _ in range(samples))
        except ImportError:
            raise SensorError("smbus2 is not installed")
        except OSError as error:
            raise SensorError(f"ADS1115 not answering at {self.address:#x}: {error}")

    def _sample(self, bus):
        # One conversion, single-ended input, +/-4.096 V range, 128 samples/s.
        setup = 0x8000 | (0b100 + self.channel) << 12 | 0x0200 | 0x0100 | 0x0080 | 0x0003
        bus.write_i2c_block_data(self.address, 1, [setup >> 8, setup & 0xFF])
        for _ in range(20):
            time.sleep(0.005)
            if bus.read_i2c_block_data(self.address, 1, 2)[0] & 0x80:
                raw = bytes(bus.read_i2c_block_data(self.address, 0, 2))
                return int.from_bytes(raw, "big", signed=True) * 4.096 / 32768
        raise SensorError("ADS1115 did not finish a conversion")

    def read(self):
        return Reading(moisture_from_volts(self.read_volts(), self.dry_volts, self.wet_volts))


class GroveHatSensor:
    """A capacitive probe plugged into a Seeed Grove Base Hat for Raspberry Pi."""

    MILLIVOLTS = 0x20  # register of analog input 0, from Seeed's grove.py

    def __init__(self, channel, i2c_address, dry_volts, wet_volts, bus_number=1):
        self.channel = channel
        # Boards with an STM32 chip answer at 0x04 and those with an MM32 at 0x08.
        self.addresses = (0x04, 0x08) if i2c_address == "auto" else (int(i2c_address, 16),)
        self.dry_volts = dry_volts
        self.wet_volts = wet_volts
        self.bus_number = bus_number

    def read_volts(self, samples=7):
        try:
            from smbus2 import SMBus

            with _i2c_lock, SMBus(self.bus_number) as bus:
                for address in self.addresses:
                    try:
                        return statistics.median(self._sample(bus, address) for _ in range(samples))
                    except OSError as error:
                        last = error
        except ImportError:
            raise SensorError("smbus2 is not installed")
        except OSError as error:
            raise SensorError(f"I2C is not available: {error}")
        raise SensorError(f"Grove Base Hat not answering: {last}")

    def _sample(self, bus, address):
        register = self.MILLIVOLTS + self.channel
        bus.write_byte(address, register)
        millivolts = bus.read_word_data(address, register)
        if millivolts > 3600:  # the HAT runs at 3.3 V
            raise SensorError(f"Grove Base Hat sent an impossible value: {millivolts} mV")
        time.sleep(0.005)
        return millivolts / 1000

    def read(self):
        return Reading(moisture_from_volts(self.read_volts(), self.dry_volts, self.wet_volts))


class SimulatedSensor:
    def __init__(self, zone_id):
        self.zone_id = zone_id

    def read(self):
        return Reading(**simulation.soil(self.zone_id).sample())


def create_sensor(zone):
    sensor = zone["sensor"]
    kind = sensor["type"]
    if kind == "flowercare":
        return FlowerCareSensor(sensor["address"])
    if kind == "flowercare_passive":
        return BroadcastSensor(sensor["address"], HHCC_SERVICE, decode_hhcc_passive)
    if kind == "bthome":
        return BroadcastSensor(sensor["address"], BTHOME_SERVICE, decode_bthome)
    if kind in ("ads1115", "grove_hat"):
        wired = ADS1115Sensor if kind == "ads1115" else GroveHatSensor
        return wired(sensor["channel"], sensor["i2c_address"], sensor["dry_volts"], sensor["wet_volts"])
    return SimulatedSensor(zone["id"])

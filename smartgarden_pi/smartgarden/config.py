"""Load, validate and save config.json."""

import copy
import json
import os
import re
import threading

# No single pump run may exceed this, whatever the config or web page asks for.
HARD_MAX_PUMP_SECONDS = 60

WIRED_SENSOR_TYPES = ("ads1115", "grove_hat")  # these need calibration
SENSOR_TYPES = ("flowercare", "flowercare_passive", "bthome", *WIRED_SENSOR_TYPES, "simulated")
PUMP_TYPES = ("usb_relay", "uhubctl", "simulated")

DEFAULTS = {
    "poll_minutes": 15,
    "database": "garden.db",
    "web": {"host": "0.0.0.0", "port": 8080, "password": ""},
    "zones": [],
}

ZONE_DEFAULTS = {
    "auto": False,
    "dry_below": 30,
    "pump_seconds": 3,
    "soak_minutes": 60,
    "max_seconds_per_day": 15,
}

# name -> (min, max) for the numbers that can be changed from the web page
ZONE_LIMITS = {
    "dry_below": (1, 95),
    "pump_seconds": (0.5, HARD_MAX_PUMP_SECONDS),
    "soak_minutes": (1, 7 * 24 * 60),
    "max_seconds_per_day": (0.5, 1800),
}


class ConfigError(Exception):
    pass


def _number(value, low, high, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{label} must be a number")
    if not low <= value <= high:  # also rejects NaN
        raise ConfigError(f"{label} must be between {low} and {high}")
    return value


def validate_zone(zone):
    """Return a complete copy of zone, or raise ConfigError."""
    if not isinstance(zone, dict):
        raise ConfigError("each zone must be an object")
    zone = {**ZONE_DEFAULTS, **copy.deepcopy(zone)}

    zone_id = zone.get("id")
    if not isinstance(zone_id, str) or not re.fullmatch(r"[a-z0-9_-]{1,32}", zone_id):
        raise ConfigError("zone id must be 1-32 characters: a-z, 0-9, - or _")
    where = f"zone '{zone_id}'"

    name = zone.setdefault("name", zone_id)
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 60:
        raise ConfigError(f"{where}: name must be 1-60 characters")
    zone["name"] = name.strip()

    if not isinstance(zone["auto"], bool):
        raise ConfigError(f"{where}: auto must be true or false")
    for key, (low, high) in ZONE_LIMITS.items():
        _number(zone[key], low, high, f"{where}: {key}")
    if zone["max_seconds_per_day"] < zone["pump_seconds"]:
        raise ConfigError(f"{where}: max_seconds_per_day is less than one pump run")

    sensor = zone.get("sensor")
    if not isinstance(sensor, dict) or sensor.get("type") not in SENSOR_TYPES:
        raise ConfigError(f"{where}: sensor.type must be one of {', '.join(SENSOR_TYPES)}")
    if sensor["type"] in ("flowercare", "flowercare_passive", "bthome"):
        if not re.fullmatch(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", str(sensor.get("address", ""))):
            raise ConfigError(f"{where}: sensor.address must look like C4:7C:8D:12:34:56")
    if sensor["type"] == "ads1115":
        channel = sensor.setdefault("channel", 0)
        if type(channel) is not int or channel not in range(4):
            raise ConfigError(f"{where}: sensor.channel must be 0, 1, 2 or 3")
        address = sensor.setdefault("i2c_address", "0x48")
        if address not in ("0x48", "0x49", "0x4a", "0x4b"):
            raise ConfigError(f"{where}: sensor.i2c_address must be 0x48, 0x49, 0x4a or 0x4b")
    if sensor["type"] == "grove_hat":
        channel = sensor.setdefault("channel", 0)
        if type(channel) is not int or channel not in (0, 2, 4, 6):
            raise ConfigError(f"{where}: sensor.channel must be 0, 2, 4 or 6, as printed on the HAT's sockets")
        address = sensor.setdefault("i2c_address", "auto")
        if address not in ("auto", "0x04", "0x08"):
            raise ConfigError(f"{where}: sensor.i2c_address must be auto, 0x04 or 0x08")
    if sensor["type"] in WIRED_SENSOR_TYPES:
        for key in ("dry_volts", "wet_volts"):
            if sensor.setdefault(key, None) is not None:
                _number(sensor[key], 0, 5, f"{where}: sensor.{key}")

    pump = zone.get("pump")
    if not isinstance(pump, dict) or pump.get("type") not in PUMP_TYPES:
        raise ConfigError(f"{where}: pump.type must be one of {', '.join(PUMP_TYPES)}")
    if pump["type"] == "usb_relay":
        if not isinstance(pump.get("port"), str) or not pump["port"]:
            raise ConfigError(f"{where}: pump.port is missing, for example /dev/ttyUSB0")
        channel = pump.setdefault("channel", 1)
        if type(channel) is not int or not 1 <= channel <= 8:
            raise ConfigError(f"{where}: pump.channel must be 1 to 8")
    if pump["type"] == "uhubctl":
        if not re.fullmatch(r"\d+(-\d+(\.\d+)*)?", str(pump.get("location", ""))):
            raise ConfigError(f"{where}: pump.location must look like 1-1.4")
        if type(pump.get("port")) is not int or not 1 <= pump["port"] <= 16:
            raise ConfigError(f"{where}: pump.port must be a hub port number")
    return zone


def validate(data):
    if not isinstance(data, dict):
        raise ConfigError("config must be a JSON object")
    result = {**copy.deepcopy(DEFAULTS), **copy.deepcopy(data)}
    if not isinstance(result["web"], dict):
        raise ConfigError("web must be an object")
    result["web"] = {**DEFAULTS["web"], **result["web"]}
    _number(result["poll_minutes"], 0.05, 1440, "poll_minutes")
    _number(result["web"]["port"], 1, 65535, "web.port")
    if not isinstance(result["web"]["password"], str):
        raise ConfigError("web.password must be text")
    if not isinstance(result["zones"], list) or not result["zones"]:
        raise ConfigError("add at least one zone")

    result["zones"] = [validate_zone(zone) for zone in result["zones"]]
    ids = [zone["id"] for zone in result["zones"]]
    if len(ids) != len(set(ids)):
        raise ConfigError("two zones have the same id")
    outputs = [
        (z["pump"]["type"], z["pump"].get("location"), z["pump"].get("port"), z["pump"].get("channel"))
        for z in result["zones"]
        if z["pump"]["type"] != "simulated"
    ]
    if len(outputs) != len(set(outputs)):
        raise ConfigError("two zones use the same pump output")
    return result


class Config:
    """Validated settings. Changes are written to disk before they take effect."""

    def __init__(self, data, path=None):
        self.data = validate(data)
        self.path = path
        self._lock = threading.Lock()

    @classmethod
    def load(cls, path):
        try:
            with open(path, encoding="utf-8") as handle:
                return cls(json.load(handle), path)
        except FileNotFoundError:
            raise ConfigError(f"{path} not found. Copy config.example.json to {path} and edit it.")
        except json.JSONDecodeError as error:
            raise ConfigError(f"{path} is not valid JSON: {error}")

    @property
    def zones(self):
        return self.data["zones"]

    def zone(self, zone_id):
        for zone in self.data["zones"]:
            if zone["id"] == zone_id:
                return zone
        raise KeyError(zone_id)

    def update_zone(self, zone_id, changes=None, sensor=None):
        """Apply changes to one zone, all or nothing."""
        with self._lock:
            new = copy.deepcopy(self.data)
            zone = next((z for z in new["zones"] if z["id"] == zone_id), None)
            if zone is None:
                raise KeyError(zone_id)
            zone.update(changes or {})
            zone["sensor"].update(sensor or {})
            new = validate(new)
            if self.path:
                temporary = f"{self.path}.tmp"
                with open(temporary, "w", encoding="utf-8") as handle:
                    json.dump(new, handle, indent=2)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.chmod(temporary, 0o600)
                os.replace(temporary, self.path)
            self.data = new

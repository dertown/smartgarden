import sys
import threading
import time
import types

import pytest

from smartgarden import controller as controller_module
from smartgarden import sensors
from smartgarden.config import Config, ConfigError
from smartgarden.controller import Busy, Controller
from smartgarden.pumps import PumpError, UsbRelayPump, relay_frame
from smartgarden.sensors import Reading, SensorError
from smartgarden.store import Store
from smartgarden.web import create_app


def zone(**changes):
    return {"id": "a", "auto": True, "dry_below": 30, "pump_seconds": 0.5, "soak_minutes": 60,
            "max_seconds_per_day": 1.5, "sensor": {"type": "simulated"}, "pump": {"type": "simulated"}, **changes}


class FakePump:
    def __init__(self):
        self.calls = []
        self.fail_on = self.fail_off = False

    def on(self):
        self.calls.append("on")
        if self.fail_on:
            raise PumpError("no relay")

    def off(self):
        self.calls.append("off")
        if self.fail_off:
            raise PumpError("unplugged")


class FakeSensor:
    moisture = 10.0
    error = None

    def read(self):
        if self.error:
            raise SensorError(self.error)
        return Reading(self.moisture)


@pytest.fixture
def rig(tmp_path, monkeypatch):
    pump, sensor = FakePump(), FakeSensor()
    monkeypatch.setattr(controller_module, "create_pump", lambda z: pump)
    monkeypatch.setattr(controller_module, "create_sensor", lambda z: sensor)
    ctl = Controller(Config({"zones": [zone()]}), Store(str(tmp_path / "t.db")))
    return types.SimpleNamespace(ctl=ctl, pump=pump, sensor=sensor, store=ctl.store)


def age(store, hours):
    """Pretend every stored watering and reading happened earlier."""
    with store._open() as db:
        db.execute("UPDATE waterings SET ts = ts - ?", (hours * 3600,))
        db.execute("UPDATE readings SET ts = ts - ?", (hours * 3600,))


# ---- decoders

def test_flowercare_decoder():
    data = bytes.fromhex("f800 00 d2040000 2a 5e01 023c00fb349b".replace(" ", ""))
    reading = sensors.decode_flowercare(data, 88)
    assert (reading.temperature, reading.light, reading.moisture, reading.conductivity, reading.battery) == (
        24.8, 1234, 42, 350, 88)
    below_zero = (-15).to_bytes(2, "little", signed=True) + data[2:]
    assert sensors.decode_flowercare(below_zero).temperature == -1.5


@pytest.mark.parametrize("data", [b"", b"\0" * 16, bytes.fromhex("aabbccddeeff99887766554433221110")])
def test_flowercare_rejects_filler(data):
    with pytest.raises(SensorError):
        sensors.decode_flowercare(data)


def test_hhcc_passive_decoder():
    reading = sensors.decode_hhcc_passive(bytes([55, 0, 215, 0, 4, 210, 91, 1, 94]))
    assert (reading.moisture, reading.temperature, reading.light, reading.battery, reading.conductivity) == (
        55, 21.5, 1234, 91, 350)


def test_bthome_decoder():
    # packet id, battery 97 %, temperature 25.06 C, moisture 30.74 %
    reading = sensors.decode_bthome(bytes.fromhex("40" "0009" "0161" "02ca09" "14020c"))
    assert (reading.battery, reading.temperature, reading.moisture) == (97, 25.06, 30.74)
    assert sensors.decode_bthome(bytes.fromhex("402f23")).moisture == 35


@pytest.mark.parametrize("data", ["", "412f23", "202f23", "4002ca09", "4014", "40f72f23"])
def test_bthome_rejects(data):
    with pytest.raises(SensorError):
        sensors.decode_bthome(bytes.fromhex(data))


def test_wired_conversion():
    assert sensors.moisture_from_volts(2.5, 2.5, 1.2) == 0
    assert sensors.moisture_from_volts(1.2, 2.5, 1.2) == 100
    assert sensors.moisture_from_volts(1.85, 2.5, 1.2) == 50
    for volts, dry, wet in [(0.0, 2.5, 1.2), (0.57, 2.5, 1.2), (3.3, 2.5, 1.2), (2, None, 1.2), (2, 1.2, 2.5)]:
        with pytest.raises(SensorError):
            sensors.moisture_from_volts(volts, dry, wet)


def test_ads1115_registers(monkeypatch):
    class Bus:
        written = []

        def __init__(self, number): pass
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def write_i2c_block_data(self, address, register, data): self.written.append((address, register, data))
        def read_i2c_block_data(self, address, register, length): return [0x80, 0] if register else [0x40, 0]

    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=Bus))
    probe = sensors.ADS1115Sensor(2, "0x48", 2.5, 1.2)
    assert probe.read_volts(1) == pytest.approx(2.048)
    assert Bus.written == [(0x48, 1, [0xE3, 0x83])]  # AIN2, 4.096 V, single shot


class GroveBus:
    """Stands in for a Grove Base Hat that answers at one address."""

    address, millivolts, asked = 0x04, 1850, []

    def __init__(self, number): pass
    def __enter__(self): return self
    def __exit__(self, *_): pass

    def write_byte(self, address, register):
        if address != self.address:
            raise OSError(121, "Remote I/O error")
        self.asked.append((address, register))

    def read_word_data(self, address, register): return self.millivolts


@pytest.fixture
def grove(monkeypatch):
    monkeypatch.setattr(GroveBus, "asked", [])
    monkeypatch.setitem(sys.modules, "smbus2", types.SimpleNamespace(SMBus=GroveBus))
    return monkeypatch


@pytest.mark.parametrize("address", [0x04, 0x08])
def test_grove_hat_found_at_either_address(grove, address):
    grove.setattr(GroveBus, "address", address)
    probe = sensors.GroveHatSensor(4, "auto", 2.5, 1.2)
    assert probe.read_volts(1) == pytest.approx(1.85)
    assert probe.read().moisture == 50
    assert set(GroveBus.asked) == {(address, 0x24)}


def test_grove_hat_errors(grove):
    with pytest.raises(SensorError, match="not answering"):
        sensors.GroveHatSensor(0, "0x08", 2.5, 1.2).read()
    grove.setattr(GroveBus, "millivolts", 0xFFFF)
    with pytest.raises(SensorError, match="impossible"):
        sensors.GroveHatSensor(0, "auto", 2.5, 1.2).read()


def test_grove_hat_calibrates_from_the_web_page(grove, tmp_path):
    config = Config({"database": str(tmp_path / "g.db"), "zones": [zone(sensor={"type": "grove_hat", "channel": 2})]})
    client = create_app(Controller(config, Store(config.data["database"]))).test_client()
    for point, millivolts in (("dry", 2400), ("wet", 1200)):
        grove.setattr(GroveBus, "millivolts", millivolts)
        answer = client.post("/api/zones/a/calibrate", json={"point": point}, headers={"X-SmartGarden": "1"})
        assert answer.status_code == 200
    grove.setattr(GroveBus, "millivolts", 1500)
    assert sensors.create_sensor(config.zone("a")).read().moisture == 75


# ---- relay

def test_relay_frames():
    assert relay_frame(1, True) == bytes.fromhex("a00101a2")
    assert relay_frame(1, False) == bytes.fromhex("a00100a1")
    assert relay_frame(2, True) == bytes.fromhex("a00201a3")


def test_relay_missing_port():
    with pytest.raises(PumpError):
        UsbRelayPump("/dev/does-not-exist").on()


# ---- watering rules

def test_waters_when_dry_then_soaks(rig):
    rig.ctl.poll()
    rig.ctl.poll()
    assert rig.pump.calls == ["on", "off"]


@pytest.mark.parametrize("moisture", [30, 80])
def test_no_water_when_moist(rig, moisture):
    rig.sensor.moisture = moisture
    rig.ctl.poll()
    assert rig.pump.calls == []


def test_no_water_without_fresh_reading(rig):
    rig.store.add_reading("a", Reading(1))
    rig.sensor.error = "not found"
    rig.ctl.poll()
    assert rig.pump.calls == []
    assert rig.ctl.status()["zones"][0]["sensor_error"] == "not found"


def test_auto_off(rig):
    rig.ctl.config.update_zone("a", {"auto": False})
    rig.ctl.poll()
    assert rig.pump.calls == []


def test_daily_limit(rig):
    for _ in range(5):
        rig.ctl.config.update_zone("a", {"auto": True})
        rig.sensor.moisture = 10
        rig.ctl.poll()
        age(rig.store, 2)
        rig.store.add_reading("a", Reading(50))  # rose, so no fault
        with rig.store._open() as db:
            db.execute("UPDATE readings SET ts = ts - 3600 WHERE moisture = 50")
    # 1.5 s a day allows at most three 0.5 s runs (a run can slightly overshoot)
    assert 2 <= rig.pump.calls.count("on") <= 3
    assert rig.ctl.fault("a") is None


def test_fault_after_no_rise(rig):
    rig.ctl.config.update_zone("a", {"max_seconds_per_day": 100})
    for _ in range(6):
        rig.ctl.poll()
        age(rig.store, 2)
    assert rig.pump.calls.count("on") == 3
    assert "did not raise moisture" in rig.ctl.fault("a")
    rig.ctl.clear_fault("a")
    rig.ctl.poll()
    assert rig.pump.calls.count("on") == 4


def test_no_fault_when_soil_rose_and_dried_again(rig):
    rig.ctl.config.update_zone("a", {"max_seconds_per_day": 100})
    for _ in range(5):
        rig.sensor.moisture = 10
        rig.ctl.poll()
        rig.sensor.moisture = 45
        rig.ctl.poll()
        age(rig.store, 2)
    assert rig.pump.calls.count("on") == 5
    assert rig.ctl.fault("a") is None


def test_clock_moved_back_does_not_water(rig):
    rig.ctl.poll()
    age(rig.store, -5)
    rig.ctl.poll()
    assert rig.pump.calls.count("on") == 1


def test_crash_is_counted(rig):
    rig.store.start_watering("a", 1.5, "auto", 10)  # app died before finish_watering
    age(rig.store, 2)
    rig.ctl.poll()
    assert rig.pump.calls == []


# ---- pump safety

def test_failed_start_still_sends_off(rig):
    rig.pump.fail_on = True
    with pytest.raises(PumpError):
        rig.ctl.water("a", 1, "manual")
    assert rig.pump.calls == ["on", "off"]
    assert rig.ctl.running_zone is None


def test_stuck_pump_blocks_its_zone_then_recovers(rig):
    rig.pump.fail_off = True
    rig.ctl.water("a", 0.5, "manual")
    assert "a" in rig.ctl.stuck
    with pytest.raises(Busy):
        rig.ctl.water("a", 0.5, "manual")
    rig.ctl.poll()
    assert rig.pump.calls.count("on") == 1
    rig.pump.fail_off = False
    rig.ctl.retry_stuck()
    assert not rig.ctl.stuck


def test_stop_and_one_pump_at_a_time(rig):
    worker = threading.Thread(target=rig.ctl.water, args=("a", 30, "manual"))
    started = time.monotonic()
    worker.start()
    while "on" not in rig.pump.calls:
        time.sleep(0.01)
    with pytest.raises(Busy):
        rig.ctl.water("a", 1, "manual")
    rig.ctl.stop_pump()
    worker.join(5)
    assert time.monotonic() - started < 5
    assert rig.pump.calls == ["on", "off"]


def test_shutdown_while_pumping(rig):
    worker = threading.Thread(target=rig.ctl.water, args=("a", 30, "manual"))
    worker.start()
    while "on" not in rig.pump.calls:
        time.sleep(0.01)
    rig.ctl.stop()
    worker.join(1)
    assert rig.pump.calls[-1] == "off"
    with pytest.raises(Busy):
        rig.ctl.water("a", 1, "manual")


def test_hard_limit(rig, monkeypatch):
    monkeypatch.setattr(controller_module, "HARD_MAX_PUMP_SECONDS", 0.1)
    assert rig.ctl.water("a", 9999, "manual") < 1


# ---- config and web

@pytest.mark.parametrize("bad", [
    {"pump_seconds": 61}, {"pump_seconds": "3"}, {"pump_seconds": float("nan")}, {"dry_below": True},
    {"auto": "yes"}, {"id": "../x"}, {"max_seconds_per_day": 0.5, "pump_seconds": 5},
    {"sensor": {"type": "flowercare", "address": "x"}}, {"pump": {"type": "usb_relay"}},
    {"pump": {"type": "uhubctl", "location": "1; rm", "port": 1}}, {"sensor": {"type": "ads1115", "channel": 4}},
    {"sensor": {"type": "grove_hat", "channel": 1}}, {"sensor": {"type": "grove_hat", "i2c_address": "0x48"}},
])
def test_config_rejects(bad):
    with pytest.raises(ConfigError):
        Config({"zones": [zone(**bad)]})


def test_example_config_is_valid():
    assert len(Config.load("config.example.json").zones) == 2


def test_web(rig):
    rig.ctl.config.data["web"]["password"] = "s3cret"
    client = create_app(rig.ctl).test_client()
    assert client.get("/api/state").status_code == 401
    auth, header = ("x", "s3cret"), {"X-SmartGarden": "1"}
    assert client.get("/", auth=auth).status_code == 200
    assert client.get("/api/state", auth=auth).json["zones"][0]["id"] == "a"
    assert client.post("/api/zones/a/water", json={}, auth=auth).status_code == 403
    post = lambda path, data: client.post(path, json=data, auth=auth, headers=header).status_code
    assert post("/api/zones/a/water", {"seconds": 600}) == 400
    assert post("/api/zones/zzz/water", {}) == 404
    assert post("/api/zones/a/settings", {"pump": {}}) == 400
    assert post("/api/zones/a/settings", {"pump_seconds": 999}) == 400
    assert post("/api/zones/a/settings", {"dry_below": 40}) == 200
    assert rig.ctl.config.zone("a")["dry_below"] == 40
    assert post("/api/zones/a/calibrate", {"point": "dry"}) == 400
    assert rig.pump.calls == []


def test_settings_survive_restart(tmp_path):
    path = tmp_path / "config.json"
    Config({"zones": [zone()]}, str(path)).update_zone("a", {"dry_below": 44})
    assert Config.load(str(path)).zone("a")["dry_below"] == 44

"""Reads sensors, decides when to water, and keeps the pumps safe."""

import logging
import threading
import time

from .config import HARD_MAX_PUMP_SECONDS
from .pumps import PumpError, create_pump
from .sensors import SensorError, create_sensor

log = logging.getLogger("smartgarden")

# Stop watering a zone after this many runs in a row with no rise in moisture.
NO_RISE_LIMIT = 3
MIN_RISE = 1.0  # percentage points


class Busy(Exception):
    """Another pump is running, or this one could not be switched off."""


class Controller:
    def __init__(self, config, store):
        self.config = config
        self.store = store
        self.running_zone = None
        self.pump_deadline = None  # monotonic time by which the pump must be off
        self.stuck = {}  # zone id -> error, for pumps that would not switch off
        self.sensor_errors = {}
        self.last_poll = None
        self.heartbeat = time.monotonic()
        self._pump_lock = threading.Lock()  # one pump at a time
        self._abort = threading.Event()
        self._wake = threading.Event()
        self._stopping = threading.Event()
        self._thread = None

    # ------------------------------------------------------------ lifecycle

    def start(self):
        self.all_off()
        self._thread = threading.Thread(target=self._loop, name="poll", daemon=True)
        self._thread.start()

    def stop(self):
        self._stopping.set()
        self._abort.set()
        self._wake.set()
        # Wait for a running pump to finish its own shutdown, then make sure.
        if self._pump_lock.acquire(timeout=15):
            self._pump_lock.release()
        self.all_off()

    def healthy(self):
        """False when the process should be restarted by the watchdog."""
        now = time.monotonic()
        deadline = self.pump_deadline
        if deadline is not None and now > deadline + 20:
            return False
        # Each zone may need several slow Bluetooth attempts.
        allowed = self.config.data["poll_minutes"] * 60 + 300 * len(self.config.zones) + 120
        return now - self.heartbeat < allowed

    def _loop(self):
        pruned = 0
        while not self._stopping.is_set():
            self.heartbeat = time.monotonic()
            try:
                self.poll()
                if time.monotonic() - pruned > 86400 or not pruned:
                    self.store.prune()
                    pruned = time.monotonic()
            except Exception:
                log.exception("poll failed")
            next_poll = time.monotonic() + self.config.data["poll_minutes"] * 60
            while not self._stopping.is_set() and time.monotonic() < next_poll:
                self.retry_stuck()
                if self._wake.wait(min(10, max(0, next_poll - time.monotonic()))):
                    self._wake.clear()
                    break

    def read_now(self):
        self._wake.set()

    # ------------------------------------------------------------ decisions

    def poll(self):
        for zone_id in [zone["id"] for zone in self.config.zones]:
            if self._stopping.is_set():
                return
            self.heartbeat = time.monotonic()
            self.check_zone(zone_id)
        self.last_poll = time.time()

    def check_zone(self, zone_id):
        zone = self.config.zone(zone_id)
        try:
            reading = create_sensor(zone).read()
        except SensorError as error:
            if self.sensor_errors.get(zone_id) != str(error):
                self.event("warning", f"Sensor: {error}", zone_id)
            self.sensor_errors[zone_id] = str(error)
            return
        if self.sensor_errors.pop(zone_id, None):
            self.event("info", "Sensor is working again", zone_id)
        self.store.add_reading(zone_id, reading)

        # Settings may have changed during a slow Bluetooth read.
        zone = self.config.zone(zone_id)
        blocked = self.why_not(zone, reading.moisture)
        if blocked is None:
            try:
                self.water(zone_id, zone["pump_seconds"], "auto", reading.moisture)
            except (PumpError, Busy) as error:
                log.warning("%s: %s", zone_id, error)

    def why_not(self, zone, moisture):
        """Reason this zone must not be watered automatically now, or None."""
        zone_id = zone["id"]
        if not zone["auto"]:
            return "automatic watering is off"
        if zone_id in self.stuck:
            return "its pump could not be switched off"
        if self.fault(zone_id):
            return "stopped by a fault"
        if moisture >= zone["dry_below"]:
            return "soil is moist enough"

        last = self.store.last_watering(zone_id)
        # A negative age means the clock moved back; waiting is the safe choice.
        if last and time.time() - last["ts"] < zone["soak_minutes"] * 60:
            return "waiting for the last watering to soak in"
        if self.store.seconds_today(zone_id) + zone["pump_seconds"] > zone["max_seconds_per_day"]:
            return "daily limit reached"
        if self._no_rise(zone_id, last, moisture):
            return "stopped by a fault"
        return None

    def _no_rise(self, zone_id, last, moisture):
        """Count automatic runs that did not raise moisture; fault at the limit."""
        if not last or last["cause"] != "auto" or last["moisture_before"] is None:
            return False
        key = f"no_rise:{zone_id}"
        record = self.store.get(key, {"count": 0, "watering": None})
        if record["watering"] != last["id"]:  # judge each watering only once
            # The soil may have dried again since the run, so use the best
            # reading seen after it, not just the current one.
            rose = self._peak_since(zone_id, last["ts"], moisture) >= last["moisture_before"] + MIN_RISE
            record = {"count": 0 if rose else record["count"] + 1, "watering": last["id"]}
            self.store.set(key, record)
        if record["count"] >= NO_RISE_LIMIT:
            message = (f"{NO_RISE_LIMIT} waterings in a row did not raise moisture. "
                       "Check the tank, the tube and the sensor, then clear this fault.")
            self.store.set(f"fault:{zone_id}", message)
            self.event("error", message, zone_id)
            return True
        return False

    def _peak_since(self, zone_id, since, moisture):
        hours = max(0, time.time() - since) / 3600
        values = [value for ts, value in self.store.history(zone_id, hours)["readings"] if ts > since]
        return max(values + [moisture])

    def fault(self, zone_id):
        return self.store.get(f"fault:{zone_id}")

    def clear_fault(self, zone_id):
        self.config.zone(zone_id)
        last = self.store.last_watering(zone_id)
        self.store.set(f"no_rise:{zone_id}", {"count": 0, "watering": last["id"] if last else None})
        self.store.set(f"fault:{zone_id}", None)
        self.event("info", "Fault cleared", zone_id)

    # ------------------------------------------------------------ pumps

    def water(self, zone_id, seconds, cause, moisture_before=None):
        """Run one pump, blocking until it is off again. Returns seconds run."""
        zone = self.config.zone(zone_id)
        seconds = min(float(seconds), HARD_MAX_PUMP_SECONDS)
        if not seconds > 0:
            raise ValueError("seconds must be more than 0")
        if self._stopping.is_set():
            raise Busy("the app is shutting down")
        if not self._pump_lock.acquire(blocking=False):
            raise Busy("another pump is running")
        try:
            if zone_id in self.stuck:
                raise Busy("this pump could not be switched off; fix that first")
            self._abort.clear()
            if self._stopping.is_set():
                raise Busy("the app is shutting down")
            pump = create_pump(zone)
            watering = self.store.start_watering(zone_id, seconds, cause, moisture_before)
            self.running_zone = zone_id
            self.pump_deadline = time.monotonic() + seconds
            started = time.monotonic()
            switched_on = False
            try:
                pump.on()
                switched_on = True
                self._abort.wait(seconds)
            except PumpError as error:
                self.event("error", f"Pump did not start: {error}", zone_id)
                raise
            finally:
                # Also after a failed on(): the command may have got through.
                off = self._switch_off(zone_id, pump)
                ran = time.monotonic() - started if switched_on else 0
                self.running_zone = None
                if off:
                    self.pump_deadline = None
                    self.store.finish_watering(watering, ran)
            self.event("info", f"Watered for {ran:.1f} s ({cause})", zone_id)
            return ran
        finally:
            self._pump_lock.release()

    def stop_pump(self):
        self._abort.set()

    def _switch_off(self, zone_id, pump, attempts=5):
        for attempt in range(attempts):
            try:
                pump.off()
                if self.stuck.pop(zone_id, None):
                    self.event("info", "Pump is off again", zone_id)
                return True
            except Exception as error:
                last = error
                if attempt + 1 < attempts:
                    time.sleep(0.3)
        if zone_id not in self.stuck:
            self.event("error", f"PUMP MAY STILL BE ON - unplug it. {last}", zone_id)
        self.stuck[zone_id] = str(last)
        self.pump_deadline = None  # reported as stuck; a restart would not help
        return False

    def retry_stuck(self):
        for zone_id in list(self.stuck):
            if self._pump_lock.acquire(blocking=False):
                try:
                    self._switch_off(zone_id, create_pump(self.config.zone(zone_id)), attempts=1)
                finally:
                    self._pump_lock.release()

    def all_off(self):
        """Switch every pump off. Returns True when all confirmed."""
        results = [self._switch_off(z["id"], create_pump(z), attempts=2) for z in self.config.zones]
        return all(results)

    # ------------------------------------------------------------ status

    def event(self, level, message, zone_id=None):
        log.log({"info": 20, "warning": 30, "error": 40}[level], "%s%s", f"{zone_id}: " if zone_id else "", message)
        try:
            self.store.add_event(level, message, zone_id)
        except Exception:  # a full disk must never stop a pump from being switched off
            log.exception("could not save event")

    def status(self):
        zones = []
        for zone in self.config.zones:
            zone_id = zone["id"]
            zones.append({
                **{key: zone[key] for key in (
                    "id", "name", "auto", "dry_below", "pump_seconds", "soak_minutes", "max_seconds_per_day")},
                "sensor_type": zone["sensor"]["type"],
                "dry_volts": zone["sensor"].get("dry_volts"),
                "wet_volts": zone["sensor"].get("wet_volts"),
                "reading": self.store.latest_reading(zone_id),
                "sensor_error": self.sensor_errors.get(zone_id),
                "last_watering": self.store.last_watering(zone_id),
                "seconds_today": round(self.store.seconds_today(zone_id), 1),
                "fault": self.fault(zone_id),
                "stuck": self.stuck.get(zone_id),
                "running": self.running_zone == zone_id,
            })
        return {
            "now": time.time(),
            "last_poll": self.last_poll,
            "poll_minutes": self.config.data["poll_minutes"],
            "simulated": any("simulated" in (z["sensor"]["type"], z["pump"]["type"]) for z in self.config.zones),
            "zones": zones,
            "events": self.store.events(),
        }

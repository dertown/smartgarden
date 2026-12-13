"""Pretend soil, so the app can be tried without any hardware."""

import random
import threading
import time

_soils = {}
_lock = threading.Lock()


class Soil:
    """Dries out steadily and gets wetter while its pump runs."""

    def __init__(self, moisture=38.0, drying_per_minute=1.5, gain_per_second=4.0):
        self.moisture = moisture
        self.drying_per_minute = drying_per_minute
        self.gain_per_second = gain_per_second
        self.pump_on = False
        self._updated = time.monotonic()
        self._lock = threading.Lock()

    def _advance(self):
        now = time.monotonic()
        elapsed = now - self._updated
        self._updated = now
        change = -self.drying_per_minute / 60 * elapsed
        if self.pump_on:
            change += self.gain_per_second * elapsed
        self.moisture = min(100.0, max(0.0, self.moisture + change))

    def set_pump(self, on):
        with self._lock:
            self._advance()
            self.pump_on = on

    def sample(self):
        with self._lock:
            self._advance()
            return {
                "moisture": round(self.moisture, 1),
                "temperature": round(21 + random.uniform(-0.3, 0.3), 1),
                "light": random.randint(800, 1100),
                "conductivity": 350,
                "battery": 90,
            }


def soil(zone_id):
    with _lock:
        return _soils.setdefault(zone_id, Soil())

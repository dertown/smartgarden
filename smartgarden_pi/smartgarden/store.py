"""SQLite storage for readings, waterings, events and fault state."""

import json
import sqlite3
import time
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    ts REAL NOT NULL, zone TEXT NOT NULL, moisture REAL NOT NULL,
    temperature REAL, light REAL, conductivity REAL, battery REAL);
CREATE INDEX IF NOT EXISTS readings_zone_ts ON readings (zone, ts);
CREATE TABLE IF NOT EXISTS waterings (
    id INTEGER PRIMARY KEY, ts REAL NOT NULL, zone TEXT NOT NULL,
    seconds REAL NOT NULL, cause TEXT NOT NULL, moisture_before REAL);
CREATE INDEX IF NOT EXISTS waterings_zone_ts ON waterings (zone, ts);
CREATE TABLE IF NOT EXISTS events (
    ts REAL NOT NULL, level TEXT NOT NULL, zone TEXT, message TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Store:
    def __init__(self, path):
        self.path = path
        with self._open() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def _open(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def add_reading(self, zone, reading):
        with self._open() as db:
            db.execute(
                "INSERT INTO readings VALUES (?,?,?,?,?,?,?)",
                (time.time(), zone, reading.moisture, reading.temperature, reading.light,
                 reading.conductivity, reading.battery),
            )

    def latest_reading(self, zone):
        with self._open() as db:
            row = db.execute("SELECT * FROM readings WHERE zone=? ORDER BY ts DESC LIMIT 1", (zone,)).fetchone()
        return dict(row) if row else None

    def start_watering(self, zone, seconds, cause, moisture_before):
        """Record a run before it starts, so a crash cannot hide it from the limits."""
        with self._open() as db:
            return db.execute(
                "INSERT INTO waterings (ts, zone, seconds, cause, moisture_before) VALUES (?,?,?,?,?)",
                (time.time(), zone, seconds, cause, moisture_before),
            ).lastrowid

    def finish_watering(self, watering_id, seconds):
        with self._open() as db:
            db.execute("UPDATE waterings SET seconds=? WHERE id=?", (round(seconds, 1), watering_id))

    def last_watering(self, zone):
        with self._open() as db:
            row = db.execute("SELECT * FROM waterings WHERE zone=? ORDER BY ts DESC LIMIT 1", (zone,)).fetchone()
        return dict(row) if row else None

    def seconds_today(self, zone):
        """Pump seconds in the last 24 hours."""
        with self._open() as db:
            return db.execute(
                "SELECT COALESCE(SUM(seconds), 0) FROM waterings WHERE zone=? AND ts>?",
                (zone, time.time() - 86400),
            ).fetchone()[0]

    def history(self, zone, hours):
        since = time.time() - hours * 3600
        with self._open() as db:
            readings = db.execute(
                "SELECT ts, moisture FROM readings WHERE zone=? AND ts>? ORDER BY ts", (zone, since)).fetchall()
            waterings = db.execute(
                "SELECT ts, seconds, cause FROM waterings WHERE zone=? AND ts>? ORDER BY ts", (zone, since)).fetchall()
        step = max(1, len(readings) // 600)  # keep the chart light
        thinned = readings[::-1][::step][::-1]  # always keeps the newest
        return {"readings": [list(r) for r in thinned], "waterings": [dict(w) for w in waterings]}

    def add_event(self, level, message, zone=None):
        with self._open() as db:
            db.execute("INSERT INTO events VALUES (?,?,?,?)", (time.time(), level, zone, message))

    def events(self, limit=30):
        with self._open() as db:
            rows = db.execute("SELECT * FROM events ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in rows]

    def get(self, key, default=None):
        with self._open() as db:
            row = db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self._open() as db:
            db.execute("INSERT OR REPLACE INTO state VALUES (?,?)", (key, json.dumps(value)))

    def prune(self, days=365):
        cutoff = time.time() - days * 86400
        with self._open() as db:
            for table in ("readings", "waterings", "events"):
                db.execute(f"DELETE FROM {table} WHERE ts<?", (cutoff,))

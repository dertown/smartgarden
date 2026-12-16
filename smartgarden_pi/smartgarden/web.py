"""Web page and JSON API."""

import hmac
import threading

from flask import Flask, Response, jsonify, render_template, request

from .config import HARD_MAX_PUMP_SECONDS, WIRED_SENSOR_TYPES, ZONE_LIMITS, ConfigError
from .controller import Busy
from .pumps import PumpError
from .sensors import SensorError, create_sensor

EDITABLE = {"name", "auto", *ZONE_LIMITS}


def create_app(controller):
    app = Flask(__name__)
    config = controller.config

    @app.before_request
    def guard():
        password = config.data["web"]["password"]
        if password:
            given = request.authorization.password if request.authorization else ""
            if not hmac.compare_digest((given or "").encode(), password.encode()):
                return Response("Password needed", 401, {"WWW-Authenticate": 'Basic realm="SmartGarden"'})
        # Other websites cannot send this header, so they cannot start a pump.
        if request.method == "POST" and request.headers.get("X-SmartGarden") != "1":
            return jsonify(error="missing X-SmartGarden header"), 403

    @app.errorhandler(KeyError)
    def unknown_zone(_):
        return jsonify(error="unknown zone"), 404

    @app.errorhandler(ConfigError)
    @app.errorhandler(ValueError)
    def bad_value(error):
        return jsonify(error=str(error)), 400

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/state")
    def state():
        return jsonify(controller.status())

    @app.get("/api/zones/<zone_id>/history")
    def history(zone_id):
        config.zone(zone_id)
        hours = request.args.get("hours", 24, type=int)
        return jsonify(controller.store.history(zone_id, min(max(hours, 1), 8760)))

    @app.post("/api/zones/<zone_id>/water")
    def water(zone_id):
        zone = config.zone(zone_id)
        seconds = body().get("seconds", zone["pump_seconds"])
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) \
                or not 0.5 <= seconds <= HARD_MAX_PUMP_SECONDS:
            raise ValueError(f"seconds must be between 0.5 and {HARD_MAX_PUMP_SECONDS}")
        if controller.running_zone:
            return jsonify(error="another pump is running"), 409
        if zone_id in controller.stuck:
            return jsonify(error="this pump could not be switched off; fix that first"), 409

        def run():
            try:
                controller.water(zone_id, seconds, "manual")
            except (PumpError, Busy) as error:
                # Pump errors are already in the event list.
                if isinstance(error, Busy):
                    controller.event("warning", f"Did not water: {error}", zone_id)

        threading.Thread(target=run, name="manual-water", daemon=True).start()
        return jsonify(ok=True), 202

    @app.post("/api/stop")
    def stop():
        controller.stop_pump()
        return jsonify(ok=True)

    @app.post("/api/read")
    def read():
        controller.read_now()
        return jsonify(ok=True), 202

    @app.post("/api/zones/<zone_id>/clear-fault")
    def clear_fault(zone_id):
        controller.clear_fault(zone_id)
        return jsonify(ok=True)

    @app.post("/api/zones/<zone_id>/settings")
    def settings(zone_id):
        changes = body()
        unknown = set(changes) - EDITABLE
        if unknown:
            raise ValueError(f"cannot change: {', '.join(sorted(unknown))}")
        config.update_zone(zone_id, changes)
        return jsonify(ok=True)

    @app.post("/api/zones/<zone_id>/calibrate")
    def calibrate(zone_id):
        zone = config.zone(zone_id)
        point = body().get("point")
        if zone["sensor"]["type"] not in WIRED_SENSOR_TYPES:
            raise ValueError("only wired sensors need calibration")
        if point not in ("dry", "wet"):
            raise ValueError("point must be dry or wet")
        try:
            volts = round(create_sensor(zone).read_volts(), 3)
        except SensorError as error:
            return jsonify(error=str(error)), 502
        config.update_zone(zone_id, sensor={f"{point}_volts": volts})
        return jsonify(ok=True, volts=volts)

    return app

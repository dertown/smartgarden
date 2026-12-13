"""Command line: python -m smartgarden <command>"""

import argparse
import logging
import os
import signal
import socket
import sys
import tempfile
import threading

from .config import Config, ConfigError
from .controller import Busy, Controller
from .pumps import PumpError, list_relay_ports
from .sensors import SensorError, create_sensor, scan
from .store import Store

log = logging.getLogger("smartgarden")

DEMO = {
    "poll_minutes": 0.1,
    "web": {"host": "127.0.0.1"},
    "zones": [
        {"id": "basil", "name": "Basil (simulated)", "auto": True, "dry_below": 35, "soak_minutes": 1,
         "max_seconds_per_day": 60, "sensor": {"type": "simulated"}, "pump": {"type": "simulated"}},
        {"id": "fern", "name": "Fern (simulated)", "dry_below": 45,
         "sensor": {"type": "simulated"}, "pump": {"type": "simulated"}},
    ],
}


def notify_systemd(message):
    address = os.environ.get("NOTIFY_SOCKET")
    if not address:
        return
    if address[0] == "@":
        address = "\0" + address[1:]
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as link:
        link.sendto(message.encode(), address)


def run(config):
    from waitress import create_server

    from .web import create_app

    web = config.data["web"]
    if not web["password"] and web["host"] not in ("127.0.0.1", "localhost", "::1"):
        log.warning("No web password set: anyone on your network can run the pumps.")

    controller = Controller(config, Store(config.data["database"]))
    server = create_server(create_app(controller), host=web["host"], port=web["port"], threads=6)
    finished = threading.Event()
    for name in ("SIGINT", "SIGTERM"):
        signal.signal(getattr(signal, name), lambda *_: finished.set())

    controller.start()
    threading.Thread(target=server.run, name="web", daemon=True).start()
    log.info("Web page: http://%s:%s", web["host"], web["port"])
    notify_systemd("READY=1")
    try:
        while not finished.wait(5):
            if controller.healthy():
                notify_systemd("WATCHDOG=1")
            else:
                log.error("Not healthy: waiting for the watchdog to restart the app")
    finally:
        notify_systemd("STOPPING=1")
        controller.stop()
        log.info("Stopped, pumps off")


def command_scan():
    print("Looking for Bluetooth plant sensors (15 seconds)...")
    try:
        sensors = scan()
        for address, name, kind in sensors:
            print(f'  {address}  {name or "(no name)"}  ->  "type": "{kind}"')
        if not sensors:
            print("  none found")
    except SensorError as error:
        print(f"  {error}")
    print("USB serial ports (a relay board shows up as CH340 or USB Serial):")
    ports = list_relay_ports()
    for port, description in ports:
        print(f"  {port}  {description}")
    if not ports:
        print("  none found")
    return 0


def command_check(config):
    """Read every sensor once. Never runs a pump."""
    failed = False
    for zone in config.zones:
        sensor = create_sensor(zone)
        try:
            if hasattr(sensor, "read_volts"):
                print(f"{zone['id']}: {sensor.read_volts():.3f} V")
            print(f"{zone['id']}: {sensor.read()}")
        except SensorError as error:
            failed = True
            print(f"{zone['id']}: FAILED - {error}")
    return 1 if failed else 0


def command_pump(config, zone_id, seconds):
    controller = Controller(config, Store(config.data["database"]))
    signal.signal(signal.SIGTERM, lambda *_: controller.stop_pump())
    signal.signal(signal.SIGINT, lambda *_: controller.stop_pump())
    ran = controller.water(zone_id, seconds, "test")
    if controller.stuck:
        return 1
    print(f"Pump ran for {ran:.1f} s and is off")
    return 0


def main():
    parser = argparse.ArgumentParser(prog="smartgarden")
    parser.add_argument("--config", default="config.json")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="start the app")
    commands.add_parser("demo", help="start the app with simulated plants, no hardware needed")
    commands.add_parser("scan", help="list Bluetooth sensors and USB relay ports")
    commands.add_parser("check", help="read every sensor once")
    commands.add_parser("off", help="switch every pump off")
    pump = commands.add_parser("pump", help="run one pump for a few seconds")
    pump.add_argument("zone")
    pump.add_argument("seconds", type=float, nargs="?", default=2)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        if args.command == "scan":
            return command_scan()
        if args.command == "demo":
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
                run(Config({**DEMO, "database": os.path.join(folder, "demo.db")}))
            return 0
        config = Config.load(args.config)
        if args.command == "check":
            return command_check(config)
        if args.command == "off":
            return 0 if Controller(config, Store(config.data["database"])).all_off() else 1
        if args.command == "pump":
            return command_pump(config, args.zone, args.seconds)
        run(config)
        return 0
    except KeyError as error:
        print(f"Unknown zone {error}", file=sys.stderr)
    except (ConfigError, PumpError, Busy, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())

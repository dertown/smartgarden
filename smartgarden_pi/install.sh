#!/bin/bash
# Installs SmartGarden Pi in this folder on Raspberry Pi OS. Safe to run again.
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"
if [ "$(id -u)" = 0 ]; then
    echo "Run this as your normal user, not with sudo." >&2
    exit 1
fi
case "$PWD" in *[[:space:]%]*) echo "Move this folder to a path without spaces." >&2; exit 1;; esac

echo "== System packages"
sudo apt-get update
sudo apt-get install -y python3-venv bluez i2c-tools

echo "== Permissions for USB relay, I2C and Bluetooth"
sudo raspi-config nonint do_i2c 0
for group in dialout i2c bluetooth; do sudo usermod -aG "$group" "$USER"; done
sudo rfkill unblock bluetooth || true

echo "== Python packages"
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt

if [ ! -f config.json ]; then
    (umask 077; .venv/bin/python - <<'EOF'
import json, secrets
config = json.load(open("config.example.json"))
config["web"]["password"] = secrets.token_urlsafe(9)
json.dump(config, open("config.json", "w"), indent=2)
EOF
    )
    echo "Created config.json with a random web password (see web.password in it)."
fi

echo "== Service"
sudo tee /etc/systemd/system/smartgarden.service >/dev/null <<EOF
[Unit]
Description=SmartGarden Pi
After=network.target bluetooth.target time-sync.target

[Service]
Type=notify
User=$USER
WorkingDirectory=$PWD
Environment=PYTHONUNBUFFERED=1
ExecStart=$PWD/.venv/bin/python -m smartgarden run
# Runs even after a crash or a watchdog kill, so a pump is never left on.
ExecStopPost=$PWD/.venv/bin/python -m smartgarden off
WatchdogSec=60
TimeoutStartSec=180
TimeoutStopSec=60
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload

cat <<EOF

Installed. Next:
  1. Reboot once so the new permissions apply:   sudo reboot
  2. Find your hardware:                         .venv/bin/python -m smartgarden scan
  3. Edit the settings:                          nano config.json
  4. Test a sensor, then a pump (hose in a cup): .venv/bin/python -m smartgarden check
                                                 .venv/bin/python -m smartgarden pump plant1 2
  5. Start it now and at every boot:             sudo systemctl enable --now smartgarden
EOF

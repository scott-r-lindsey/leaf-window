#!/usr/bin/env bash
# First installation only. Review this file and the service before running it.
set -euo pipefail
cd "$(dirname "$0")/.."
base=/opt/leaf-window
cfg=/etc/leaf-window
test "$(id -u)" = 0 || { echo "Run with sudo after reviewing docs/setup.md"; exit 1; }
getent group bluetooth >/dev/null || { echo "Missing bluetooth group"; exit 1; }
python3 -c 'import sys; assert sys.version_info >= (3,11)'
for path in "$base" "$cfg" /etc/systemd/system/leaf-window.service /var/lib/leaf-window; do
    if [[ -e $path || -L $path ]]; then echo "Existing installation at $path. No changes made."; exit 1; fi
done
if getent passwd leaf-window >/dev/null; then echo "Account already exists"; exit 1; fi
install -d -m 0755 "$base" "$cfg"
install -m 0644 monitor.py read_soc.py adaptive.py doctor.py requirements.txt "$base/"
python3 -m venv "$base/.venv"
"$base/.venv/bin/python" -m pip install -r "$base/requirements.txt"
useradd --system --user-group --groups bluetooth --no-create-home --shell /usr/sbin/nologin leaf-window
install -m 0600 deploy/reader.example "$cfg/reader.env"
install -m 0600 /dev/null "$cfg/mqtt-password"
systemd-analyze verify "$PWD/deploy/leaf-window.service"
install -m 0644 deploy/leaf-window.service /etc/systemd/system/
systemctl daemon-reload
echo "Staged only. Complete private configuration and the one-shot check in docs/setup.md."

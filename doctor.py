"""Offline preflight. Never print configuration values or contact a device."""

import importlib.util
import os
from pathlib import Path
import re
import sys


def validate(env, bluetooth_only=False):
    if not re.fullmatch(
        r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", env.get("LEAF_BLE_ADDRESS", "")
    ):
        raise ValueError("Set LEAF_BLE_ADDRESS privately to the adapter address")
    if not re.fullmatch(r"hci[0-9]+", env.get("LEAF_CONTROLLER", "hci0")):
        raise ValueError("Check LEAF_CONTROLLER")
    if bluetooth_only:
        return
    for key in ("MQTT_HOST", "MQTT_USER"):
        if not env.get(key, "").strip():
            raise ValueError("Set " + key)
    port = env.get("MQTT_PORT", "8883")
    if not re.fullmatch("[0-9]{1,5}", port) or not 1 <= int(port) <= 65535:
        raise ValueError("Check MQTT_PORT")
    if env.get("ENABLE_METER_HINT", "0") not in ("0", "1"):
        raise ValueError("ENABLE_METER_HINT must be 0 or 1")
    if env.get("MQTT_CA") and not os.access(env["MQTT_CA"], os.R_OK):
        raise ValueError("MQTT_CA is unreadable")
    if not (
        Path(env.get("CREDENTIALS_DIRECTORY", "/nonexistent")) / "password"
    ).is_file():
        raise ValueError("Missing systemd password credential")


def check():
    checks = {
        "Python 3.11+": sys.version_info >= (3, 11),
        "Linux": sys.platform.startswith("linux"),
        "BLE library": importlib.util.find_spec("bleak") is not None,
        "MQTT library": importlib.util.find_spec("paho") is not None,
        "System D-Bus": Path("/run/dbus/system_bus_socket").exists(),
        "Bluetooth radio": any(Path("/sys/class/bluetooth").glob("hci*")),
        "timesyncd synchronization marker": Path(
            "/run/systemd/timesync/synchronized"
        ).exists(),
    }
    for label, ok in checks.items():
        print("PASS" if ok else "CHECK", label)
    return all(checks.values())


if __name__ == "__main__":
    sys.exit(0 if check() else 1)

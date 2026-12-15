# Install on a Raspberry Pi

## Requirements

- A Linux Pi with Python 3.11+, systemd, systemd-timesyncd, BlueZ, a Bluetooth radio, the bluetooth group and a local network connection. The reference deployment used 64-bit Raspberry Pi OS Lite. The portable installer is for a fresh host.
- A compatible BLE diagnostic adapter and a vehicle you have permission to monitor. Check [the transport and battery profile](field-notes.md) first.
- A TLS MQTT broker, a dedicated login and the [Home Assistant MQTT integration](https://www.home-assistant.io/integrations/mqtt/) with discovery enabled. The broker name must match its certificate. This release uses the default discovery prefix and supports one car per topic set.

The example uses a window location with a clear path toward the parked car. Check Bluetooth reception separately from Wi-Fi. A metal enclosure can make the Bluetooth link unreliable.

## 1. Local checks

From the checkout, run the tests and inspect the installer. On a Debian-family Pi you may need the distribution packages python3-venv, bluez and ca-certificates.

```sh
python3 -B -m unittest
python3 doctor.py
cat deploy/install.sh deploy/leaf-window.service
```

The doctor command never scans for devices. It reports local prerequisites. Missing Python packages are expected before installing. A time sync warning matters because the reader waits for the systemd-timesyncd marker to avoid publishing a bad timestamp. Other time sync providers need a corresponding readiness check.

## 2. Stage the reader

Run only after reviewing the scripts. This creates a dedicated system account, an isolated Python environment with pinned dependencies, root-owned configuration templates and a disabled service. It refuses to overwrite an existing installation. A partial install needs manual review before retrying.

```sh
sudo bash deploy/install.sh
/opt/leaf-window/.venv/bin/python /opt/leaf-window/doctor.py
sudoedit /etc/leaf-window/reader.env
sudoedit /etc/leaf-window/mqtt-password
```

Use a private local editor. Keep the password alone on one line in the second file. Never put credentials in this repository, terminal arguments, screenshots or an agent transcript.

| Setting | Meaning |
| --- | --- |
| LEAF_BLE_ADDRESS | Your adapter's BLE address from your local pairing tools. Confirm its identity privately. |
| LEAF_CONTROLLER | Linux radio, usually hci0. Select the correct controller if more than one is present. |
| MQTT_HOST / MQTT_PORT | TLS hostname and port, typically 8883. Omit URL schemes. |
| MQTT_USER | Dedicated broker account. |
| MQTT_CA | Empty uses system trust. For a private CA give an absolute path to its readable public CA certificate outside the checkout. Never copy a broker private key. |
| ENABLE_METER_HINT | Start at 0. Enable only after configuring the optional [meter](meter.md). |

Grant the reader permission to publish retained messages to `homeassistant/sensor/leaf_window/battery/config` and `leaf_window/battery/state`. The optional hint requires subscribe access to `leaf_window/meter/active`. Home Assistant needs permission to receive discovery and state and, if used, publish that hint. Limit access to those topics to trusted devices. The password is delivered by systemd LoadCredential. Keep both configuration files root-owned with mode 0600.

## 3. Supervise a single reading

Park safely, close any phone app using the adapter and check the service is inactive. Use the vehicle's normal powered-on state. This command runs the installed reader as its dedicated user, reads the private configuration and tries one battery request. It does not publish or enable the service.

```sh
systemctl is-active leaf-window.service
sudo systemd-run --wait --pipe --collect \
  --property=User=leaf-window --property=SupplementaryGroups=bluetooth \
  --property=EnvironmentFile=/etc/leaf-window/reader.env \
  /opt/leaf-window/.venv/bin/python -Bu /opt/leaf-window/read_soc.py
```

Expect a BMS SOC percentage. If the reader cannot get one, stop here and use [field notes](field-notes.md). A detected adapter alone proves only that Bluetooth is working. Keep real logs private.

## 4. Start a monitored trial

```sh
sudo systemctl start leaf-window.service
systemctl is-active leaf-window.service
sudo journalctl -u leaf-window.service -n 25 --no-pager
```

Check for a measured and published reading. In Home Assistant, look for the LEAF Window device. Confirm the percentage and its measured_at attribute advance during an awake period. Add [the card](../home-assistant/card.yaml) as a manual dashboard card, adjusting the entity ID if Home Assistant assigned a different one. The timestamp reflects the validated response. An unchanged percentage can have a newer timestamp.

After verifying recovery, power use and compatibility, opt into startup with `sudo systemctl enable leaf-window.service`. To pause for a phone session use `sudo systemctl stop leaf-window.service`. Restart after configuration changes.

## Stop or roll back

Run `sudo systemctl disable --now leaf-window.service` and verify it is inactive. Disable the optional automation. The retained entity may still show the old measurement. Revoke the dedicated MQTT login if retiring the reader. Preserve any previously working installation separately before an upgrade. Restore its scripts, environment and unit as a matching set, reload systemd and start only that reader. Keep /etc/leaf-window and /var/lib/leaf-window private.

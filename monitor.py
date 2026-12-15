"""Persistent Leaf reader with a latest-value MQTT outbox."""

import asyncio
import datetime as dt
import json
import math
import os
from pathlib import Path
import ssl
import signal
import adaptive
import time

STATE = "leaf_window/battery/state"
DISCOVERY = "homeassistant/sensor/leaf_window/battery/config"
CONFIG = {
    "name": "Battery",
    "unique_id": "leaf_window_traction_battery_soc",
    "default_entity_id": "sensor.leaf_window_battery",
    "device": {
        "identifiers": ["leaf_window"],
        "name": "LEAF Window",
        "manufacturer": "Community",
        "model": "BLE battery reader",
    },
    "device_class": "battery",
    "unit_of_measurement": "%",
    "state_topic": STATE,
    "value_template": "{{ value_json.percent }}",
    "json_attributes_topic": STATE,
    "suggested_display_precision": 1,
    "qos": 1,
}


def sample(pct, when):
    if not math.isfinite(pct) or not 0 <= pct <= 100 or when.utcoffset() is None:
        raise ValueError("Invalid battery sample")
    return dict(percent=pct, measured_at=when.isoformat(timespec="seconds"))


def mqtt_client():
    import paho.mqtt.client as mqtt

    directory = Path(os.environ["CREDENTIALS_DIRECTORY"])
    auth = dict(
        username=os.environ["MQTT_USER"],
        password=(directory / "password").read_text().strip(),
    )
    tls = ssl.create_default_context(cafile=os.getenv("MQTT_CA") or None)
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.username_pw_set(**auth)
    client.tls_set_context(tls)
    return client


class Charging:
    def __init__(self):
        self.until = 0

    def update(self, payload, retained=False):
        if retained or len(payload) > 128:
            return
        try:
            data = json.loads(payload)
            stamp = data["at"]
            if type(stamp) is not int or not -3 <= time.time() - stamp < 45:
                return
            if type(data["active"]) is not bool:
                return
            active = data["active"]
        except (ValueError, KeyError, TypeError):
            return
        if active != self():
            print("Fresh charging hint" if active else "Charging hint ended")
        self.until = stamp + 45 if active else 0

    def __call__(self):
        return time.time() < self.until

    def listen(self):
        client = mqtt_client()

        def subscribe(client, userdata, flags, reason, properties):
            if not reason.is_failure:
                client.subscribe("leaf_window/meter/active")

        def receive(client, userdata, message):
            self.update(message.payload, message.retain)

        client.on_connect = subscribe
        client.on_message = receive
        client.connect_async(
            os.environ["MQTT_HOST"], int(os.getenv("MQTT_PORT", "8883")), keepalive=30
        )
        client.loop_start()
        return client


def publish(value=None):
    from threading import Event

    client = mqtt_client()
    messages = [(DISCOVERY, json.dumps(CONFIG), 1, True)]
    if value is not None:
        messages.append((STATE, json.dumps(value), 1, True))
    connected = Event()

    def ready(client, userdata, flags, reason, properties):
        if not reason.is_failure:
            connected.set()

    client.on_connect = ready
    client.connect(
        os.environ["MQTT_HOST"], int(os.getenv("MQTT_PORT", "8883")), keepalive=15
    )
    client.loop_start()
    try:
        if not connected.wait(6):
            raise TimeoutError("Broker did not accept session")
        for message in messages:
            result = client.publish(*message)
            result.wait_for_publish(timeout=5)
            if not result.is_published():
                raise TimeoutError("Missing broker acknowledgement")
    finally:
        client.disconnect()
        client.loop_stop()


class Outbox:
    def __init__(self, directory):
        self.pending = directory / "pending.json"
        self.marker = directory / "discovered"
        self.changed = asyncio.Event()

    def record(self, pct):
        value = sample(pct, dt.datetime.now(dt.timezone.utc))
        tmp = self.pending.with_suffix(".tmp")
        tmp.write_text(json.dumps(value))
        tmp.replace(self.pending)
        self.changed.set()
        print("Measured battery", value["percent"], value["measured_at"])

    async def deliver(self):
        payload = self.pending.read_text() if self.pending.exists() else None
        if payload is None and self.marker.exists():
            return
        value = json.loads(payload) if payload else None
        await asyncio.to_thread(publish, value)
        self.marker.touch()
        if value is not None:
            # A later sample can arrive while the broker acknowledges this one.
            if self.pending.read_text() == payload:
                self.pending.unlink()
            print("Published battery reading", value["percent"], value["measured_at"])

    async def pump(self):
        while True:
            self.changed.clear()
            try:
                await self.deliver()
            except Exception as exc:
                print("MQTT delivery delayed", type(exc).__name__)
                await asyncio.sleep(15)
                continue
            await self.changed.wait()


async def main():
    stop = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(sig, stop.set)
    from doctor import validate

    validate(os.environ)
    print("Waiting for time synchronization")
    while not Path("/run/systemd/timesync/synchronized").exists():
        await adaptive.wait(stop, 3)
        if stop.is_set():
            return
    outbox = Outbox(Path(os.environ["STATE_DIRECTORY"]))
    charging = Charging()
    listener = charging.listen() if os.getenv("ENABLE_METER_HINT") == "1" else None
    publisher = asyncio.create_task(outbox.pump())
    try:
        await adaptive.watch(outbox.record, stop, charging)
    finally:
        if listener is not None:
            listener.disconnect()
            listener.loop_stop()
        publisher.cancel()
        await asyncio.gather(publisher, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())

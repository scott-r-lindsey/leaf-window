# LEAF Window

**Read your Nissan LEAF’s battery percentage from a Raspberry Pi by the window.** Send the measured value and its timestamp to Home Assistant over local MQTT. Try the whole timing experiment with a laptop first.

[Quick start](#try-it-without-a-car) · [Work with an agent](docs/agent-guide.md) · [Install on a Pi](docs/setup.md) · [Meter and estimates](docs/meter.md) · [Field notes](docs/field-notes.md)

```text
LEAF → BLE diagnostic adapter → Raspberry Pi → MQTT over TLS → Home Assistant
                                     ↑                              │
                                     └── optional charging hint ────┘
```

This started with a 2013 LEAF carrying a 2018 replacement battery. The reader could see the Bluetooth adapter from indoors, even when the battery controller wouldn’t answer. A two-minute polling interval could miss an entire trip out of the driveway. Reusing the connection and checking more often during metered charging helped.

**Compatibility is narrow.** One vehicle and battery combination has been tried. This version expects a BLE ELM327-compatible adapter with a specific serial characteristic and an eight-frame battery reply. A model year alone cannot establish compatibility. Independent community project, unaffiliated with Nissan or the LeafSpy app.

## Try it without a car

Use Python 3.11 or newer. These commands run locally with the standard library. They need no Bluetooth, MQTT, credentials or car.

```sh
git clone https://github.com/scott-r-lindsey/leaf-window.git
cd leaf-window
python3 demo.py
python3 -B -m unittest
```

The demo opens a simulated 30-second window starting at second 15. Both runs hold supply voltage at 13.1 V. The demo assumes an established Bluetooth session, prior failed reads and 1.2 seconds per exchange.

| Synthetic result | What it means |
| --- | --- |
| No reads without the hint | The next scheduled request falls outside the window. |
| Reads at 21.2, 32.4 and 43.6 seconds with the hint | The reader tries sooner and keeps polling after success. |
| 62.00% measured → 64.13% projected | A separate example adds 0.96 kWh at the wall using assumed losses and usable capacity. |
| Interrupted projection returns null | The estimate pauses while the meter is idle. |
| Resumed forecast of 63.98% | A separate replay learns 2.00 points per wall kWh and includes both runs since the last measurement. |
| [Loss of updates](docs/meter.md#simulate-loss-of-updates) | A synthetic counter reaches its energy threshold after two hours. A stalled counter reaches the backup time after two hours and fifteen minutes. |

Try `python3 demo.py --start 42 --duration 8` to find the limits. Timing on a car varies.

## Bring your agent

Paste this into a coding agent with access to your clone.

> Read AGENTS.md and docs/agent-guide.md. Start offline. Run the demo and tests, explain the difference between a measured and estimated percentage, and create a compatibility checklist for my car. Ask me for missing hardware details. Do not connect to a vehicle, install anything, change Home Assistant or request secrets yet.

The [agent guide](docs/agent-guide.md) includes follow-up prompts, expected evidence, stop conditions and a report template. You can also follow the [manual setup](docs/setup.md).

## What you get

- A Linux BLE reader with supply checks, response validation, adaptive retries and a local outbox for the newest unsent reading.
- A Home Assistant MQTT discovery sensor and [dashboard card](home-assistant/card.yaml) with the last measurement time.
- An optional [automation blueprint](home-assistant/charging-hint.yaml) to shorten retries with a dedicated meter.
- An offline [projection tool](docs/meter.md) that learns from measured readings and estimates the wall energy and time remaining to a chosen percentage. Only measured values go to the battery sensor.

## Before connecting

The reader sends diagnostic requests. It does not control charging, operate relays or enforce a charge limit. Bluetooth and diagnostic traffic can consume auxiliary power, interfere with a phone session or affect vehicle sleep. Start with one supervised reading on a parked vehicle. Stop on unexpected vehicle behavior or repeated bus errors. Keep your existing charge limits and protections independent of this project.

A retained MQTT percentage can be old. Check **measured_at** before using it. See [limitations and troubleshooting](docs/field-notes.md) before relying on a reading.

## Share a result

Open a [compatibility report](https://github.com/scott-r-lindsey/leaf-window/issues/new?template=compatibility.md). Unknown and unsuccessful combinations are useful. Share only summaries. Keep VINs, addresses, exact times, locations, broker configuration, raw vehicle traces and credentials private.

## License

[MIT License](LICENSE) · Copyright © 2026 Scott Lindsey

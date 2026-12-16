"""Replay a private wall-meter CSV locally. All times are elapsed seconds."""

import argparse
import csv
import math
from collections import deque

from projection import assumed_rate, calibration, projection_state


def meter_value(raw):
    if raw in ("unavailable", "unknown"):
        return None
    value = float(raw)
    if not math.isfinite(value) or value < 0:
        raise ValueError("Invalid meter sample")
    return value


def estimate(rows, percent, capacity, efficiency, target=None):
    rate = assumed_rate(capacity, efficiency)
    if not 0 <= percent <= 100 or (target is not None and not 0 <= target <= 100):
        raise ValueError("Invalid percentage")
    power, energy = [], []
    reading = (percent, 0)
    samples = deque(maxlen=20)
    for row in rows:
        t = int(row["seconds"])
        if (not power and t != 0) or (power and t <= power[-1][0]):
            raise ValueError("Expected increasing times from zero")
        w, e = meter_value(row["watts"]), meter_value(row["kwh"])
        power.append((t, w))
        energy.append((t, e))
        if row.get("measured_percent", "") != "":
            pct = float(row["measured_percent"])
            if not 0 <= pct <= 100 or (t == 0 and pct != percent):
                raise ValueError("Invalid measurement")
            if t:
                sample = calibration(reading, (pct, t), power, energy)
                if sample:
                    samples.append(sample)
                reading = (pct, t)
                # Keep the measured row as the next wall-meter baseline.
                power, energy = power[-1:], energy[-1:]
    if not power:
        raise ValueError("Empty history")
    if samples:
        gain, kwh = map(sum, zip(*samples))
        rate = gain / kwh
    result, waiting = projection_state(reading, power, energy, power[-1][0], rate)
    if not result:
        return "Calibrating" if waiting else "Projection unavailable"
    pct, added = result
    output = f"Projected at last sample {pct:.2f}%    Wall energy {added:.3f} kWh"
    if samples:
        output += f"    Learned {rate:.3f} points/kWh from {len(samples)} interval"
        if len(samples) != 1:
            output += "s"
    else:
        output += f"    Assumed {rate:.3f} points/kWh"
    if target is not None:
        remaining = max(0, target - pct) / rate
        minutes = math.ceil(remaining * 60000 / power[-1][1])
        output += (
            f"    To {target:g}% at current draw: {remaining:.3f} kWh (~{minutes} min)"
        )
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=argparse.FileType("r"))
    parser.add_argument("--percent", type=float, required=True)
    parser.add_argument("--capacity", type=float, required=True, help="usable kWh")
    parser.add_argument(
        "--efficiency", type=float, required=True, help="fraction from 0 to 1"
    )
    parser.add_argument(
        "--target", type=float, help="optional percentage for an offline time estimate"
    )
    args = parser.parse_args()
    try:
        print(
            estimate(
                csv.DictReader(args.csv),
                args.percent,
                args.capacity,
                args.efficiency,
                args.target,
            )
        )
    except (KeyError, TypeError, ValueError, OverflowError, csv.Error):
        parser.error("Invalid session. See docs/meter.md for format and units.")

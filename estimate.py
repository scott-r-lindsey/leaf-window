"""Project one session from a private CSV file. Times are seconds since the reading."""

import argparse
import csv
import math
from projection import project, calibrating


def estimate(rows, percent, capacity, efficiency):
    power = []
    energy = []
    for row in rows:
        t = int(row["seconds"])
        w = float(row["watts"])
        e = float(row["kwh"])
        if (
            not math.isfinite(w)
            or not math.isfinite(e)
            or min(t, w, e) < 0
            or (power and t <= power[-1][0])
        ):
            raise ValueError
        power.append((t, w))
        energy.append((t, e))
    if not power or power[0][0] != 0 or not 0 <= percent <= 100:
        raise ValueError
    reading = (percent, 0)
    end = power[-1][0]
    result = project(
        reading, power, energy, end, capacity=capacity, efficiency=efficiency
    )
    if result:
        return f"Projected at last sample {result[0]:.2f}%    Wall energy {result[1]:.3f} kWh"
    return (
        "Calibrating"
        if calibrating(reading, power, energy, end)
        else "Projection unavailable"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=argparse.FileType("r"))
    parser.add_argument("--percent", type=float, required=True)
    parser.add_argument("--capacity", type=float, required=True, help="usable kWh")
    parser.add_argument(
        "--efficiency", type=float, required=True, help="fraction from 0 to 1"
    )
    args = parser.parse_args()
    try:
        print(
            estimate(
                csv.DictReader(args.csv), args.percent, args.capacity, args.efficiency
            )
        )
    except (KeyError, TypeError, ValueError, csv.Error):
        parser.error("Invalid session. See docs/meter.md for format and units.")

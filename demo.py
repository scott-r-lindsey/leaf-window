"""Exercise the real decoder and retry policy using a synthetic 30-second wake."""

import argparse
import json
from adaptive import Schedule
from read_soc import decode
from test_soc import synthetic
from projection import project, calibrating


def replay(start=15, duration=30, hint=True):
    policy = Schedule()
    for _ in range(5):
        policy.result(0, 13.1, None)
    t = 0
    samples = []
    while t < start + duration:
        t = policy.deadline(hint) + 1.2
        if t >= start + duration:
            break
        pct = decode(synthetic(620000)) if t >= start else None
        policy.result(t, 13.1, pct)
        if pct is not None:
            samples.append(round(t, 1))
    return samples


def example(start, duration):
    energy = [(n * 60, 100 + n * 0.016) for n in range(61)]
    battery = (decode(synthetic(620000)), 0)
    power = [(0, 960)]
    projected, kwh = project(battery, power, energy, 3600)
    return dict(
        source="synthetic",
        measured_percent=battery[0],
        wake_seconds=[start, start + duration],
        reads_without_hint=replay(start, duration, False),
        reads_with_hint=replay(start, duration),
        first_minute=(
            "Calibrating"
            if calibrating(battery, power, energy[:1], 30)
            else "Unavailable"
        ),
        wall_kwh=round(kwh, 3),
        projected_percent=round(projected, 2),
        interrupted_projection=project(battery, power + [(2000, 0)], energy, 3600),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=15)
    parser.add_argument("--duration", type=int, default=30)
    args = parser.parse_args()
    if not 0 <= args.start <= 600 or not 1 <= args.duration <= 600:
        parser.error("Use 0–600 for start and 1–600 for duration, in seconds")
    print(json.dumps(example(args.start, args.duration), indent=2))

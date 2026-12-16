"""Project from a verified Leaf reading and cumulative wall meter history."""

from bisect import bisect_right

CAPACITY_KWH = 36.0
EFFICIENCY = 0.80
DEFAULT_RATE = 100 * EFFICIENCY / CAPACITY_KWH  # percentage points per wall kWh
ACTIVE_W = 200
MAX_START_AGE = 24 * 3600


def bridge_idle_gaps(power, energy):
    """Ignore a brief paired reconnect only at zero W and unchanged kWh."""

    def gaps(rows):
        for i in range(1, len(rows) - 1):
            t, v = rows[i]
            u, after = rows[i + 1]
            if (
                v is None
                and after is not None
                and rows[i - 1][1] == after
                and 0 < u - t <= 5
            ):
                yield i, t, u, after

    drop_power, drop_energy = set(), set()
    for i, t, u, watts in gaps(power):
        if watts != 0:
            continue
        for j, a, b, _ in gaps(energy):
            if abs(t - a) <= 1 and abs(u - b) <= 1 and max(u, b) - min(t, a) <= 5:
                drop_power.add(i)
                drop_energy.add(j)
                break
    if not drop_power:
        return power, energy
    return (
        [r for i, r in enumerate(power) if i not in drop_power],
        [r for i, r in enumerate(energy) if i not in drop_energy],
    )


def intervals(power, measured, end):
    """Return charging intervals, requiring known power from the anchor onward."""
    i = bisect_right(power, measured, key=lambda r: r[0]) - 1
    if i < 0:
        return []
    runs = []
    start = None
    for t, watts in power[i:]:
        if t > end:
            break
        if watts is None:
            return []
        if watts > ACTIVE_W:
            if start is None:
                start = max(measured, t)
        elif start is not None:
            runs.append((start, t))
            start = None
    if start is not None:
        runs.append((start, None))
    return runs


def meter_window(energy, measured, end, runs):
    i = bisect_right(energy, measured, key=lambda r: r[0]) - 1
    samples = energy[max(0, i) : bisect_right(energy, end, key=lambda r: r[0])]
    if not samples or any(v is None for _, v in samples):
        return
    if i < 0 and samples[0][0] - measured > 90:
        return
    # Unchanged counters need not be recorded while the plug is idle.
    for (t, a), (u, b) in zip(samples, samples[1:]):
        if not 0 < u - t or not 0 <= b - a <= 0.04:
            return
        if u - t > 100 and any(
            min(u, stop or end) - max(t, start) > 100 for start, stop in runs
        ):
            return
    for index, (start, stop) in enumerate(runs):
        if stop is not None:
            # Require evidence of metering for each completed charge.
            next_start = runs[index + 1][0] if index + 1 < len(runs) else end
            j = bisect_right(samples, start, key=lambda r: r[0])
            if (
                j == len(samples)
                or samples[j][0] > min(stop + 90, next_start)
                or samples[j][0] - start > 100
            ):
                return
            k = bisect_right(samples, stop, key=lambda r: r[0])
            if k and stop - samples[k - 1][0] > 100 and stop - start > 100:
                return
    return samples


def projection_state(reading, power, energy, end, rate=DEFAULT_RATE):
    if not reading or not power or not energy:
        return None, False
    pct, measured = reading
    if end < measured or not 0 <= pct <= 100:
        return None, False
    power, energy = bridge_idle_gaps(power, energy)
    runs = intervals(power, measured, end)
    if not runs or runs[-1][1] is not None or runs[-1][0] - measured > MAX_START_AGE:
        return None, False
    samples = meter_window(energy, measured, end, runs)
    if not samples:
        return None, False
    start = runs[-1][0]
    live = [t for t, v in samples if t >= start]
    if len(live) < 2:
        return None, end - start <= (150 if live else 100) and (
            not live or live[0] - start <= 90
        )
    if live[0] - start > 90 or end - live[-1] > 90:
        return None, False
    added = samples[-1][1] - samples[0][1]
    return (min(100.0, pct + added * rate), added), False


def assumed_rate(capacity, efficiency):
    if not (0 < capacity <= 200 and 0 < efficiency <= 1):
        raise ValueError("Check usable capacity and efficiency")
    return 100 * efficiency / capacity


def project(
    reading, power, energy, end, *, capacity=CAPACITY_KWH, efficiency=EFFICIENCY
):
    """Project from ordered samples using the caller's pack assumptions."""
    rate = assumed_rate(capacity, efficiency)
    return projection_state(reading, power, energy, end, rate)[0]


def calibrating(reading, power, energy, now):
    return projection_state(reading, power, energy, now)[1]


def calibration(before, after, power, energy):
    """Only learn across a single metered charge closely bracketed by BMS reads."""
    low, t = before
    high, u = after
    if u - t < 1200 or high - low < 1:
        return
    power, energy = bridge_idle_gaps(power, energy)
    runs = intervals(power, t, u)
    if len(runs) != 1 or not 0 <= low < high <= 100:
        return
    start, stop = runs[0]
    if start - t > 3600 or (stop and u - stop > 1800):
        return
    samples = meter_window(energy, t, u, runs)
    if not samples or samples[0][0] > t or u - samples[-1][0] > (1890 if stop else 90):
        return
    added = samples[-1][1] - samples[0][1]
    gain = high - low
    if added >= 0.75 and 1.4 <= gain / added <= 3.0:
        return gain, added

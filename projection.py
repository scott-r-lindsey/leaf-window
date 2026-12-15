"""Estimate Leaf charge from one uninterrupted wall-meter session."""

from bisect import bisect_right

CAPACITY_KWH = 36.0
EFFICIENCY = 0.80
ACTIVE_W = 200
MAX_AGE = 24 * 3600
PLUG_DELAY = 600


def project(
    reading, power, energy, end, *, capacity=CAPACITY_KWH, efficiency=EFFICIENCY
):
    """Inputs are timestamp-ordered (epoch seconds, value) samples, ending at end."""
    if not (0 < capacity <= 200 and 0 < efficiency <= 1):
        raise ValueError("Check usable capacity and efficiency")
    if not reading or not power or not energy:
        return None
    pct, measured = reading
    if not 0 <= end - measured <= MAX_AGE or not 0 <= pct <= 100:
        return None
    if power[0][0] > measured or power[-1][1] is None:
        return None
    # A reading can predate plugging in. Do not carry it across a disconnect.
    active_since = None
    i = max(0, bisect_right(power, measured, key=lambda p: p[0]) - 1)
    for t, watts in power[i:]:
        if watts is None or t > end:
            return None
        if watts > ACTIVE_W:
            if active_since is None:
                active_since = max(measured, t)
        elif active_since is not None:
            return None
    if active_since is None or active_since - measured > PLUG_DELAY:
        return None
    # Skip the partial minute straddling the measurement. No pre-read energy.
    samples = [(t, v) for t, v in energy if active_since <= t <= end]
    if (
        len(samples) < 2
        or samples[0][0] - active_since > 90
        or end - samples[-1][0] > 90
    ):
        return None
    if any(v is None for t, v in samples):
        return None
    for (t, a), (u, b) in zip(samples, samples[1:]):
        # Reject missing minutes, resets and jumps beyond this circuit's normal draw.
        if not 0 < u - t <= 100 or not 0 <= b - a <= 0.04:
            return None
    added = samples[-1][1] - samples[0][1]
    return min(100.0, pct + added * 100 * efficiency / capacity), added


def calibrating(reading, power, energy, now):
    """True only during the wait for two post-anchor meter samples."""
    if not reading or not power or not energy:
        return False
    pct, measured = reading
    if not 0 <= pct <= 100 or not 0 <= now - measured <= PLUG_DELAY + 150:
        return False
    i = bisect_right(power, measured, key=lambda p: p[0]) - 1
    if i < 0:
        return False
    start = None
    for stamp, watts in power[i:]:
        if watts is None:
            return False
        if watts > ACTIVE_W:
            if start is None:
                start = max(measured, stamp)
        elif start is not None:
            return False
    if start is None or start - measured > PLUG_DELAY or not 0 <= now - start <= 150:
        return False
    i = bisect_right(energy, start, key=lambda p: p[0])
    samples = [(t, v) for t, v in energy[max(0, i - 1) :] if t >= start]
    if len(samples) >= 2 or now - energy[-1][0] > 135:
        return False
    if not samples and now - start > 105:
        return False
    if samples and samples[0][0] - start > 90:
        return False
    window = energy[max(0, i - 1) :]
    return all(v is not None for _, v in window) and all(
        0 < u - t <= 100 and 0 <= b - a <= 0.04
        for (t, a), (u, b) in zip(window, window[1:])
    )

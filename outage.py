"""Offline comparison of a meter threshold and a backup time budget."""

from dataclasses import dataclass
from math import ceil, isfinite


@dataclass(frozen=True)
class Budget:
    threshold_wh: int
    deadline: int

    def observe(self, seconds, counter_wh):
        """Return the first limit observed in a replay, including a stalled meter."""
        if counter_wh is not None and counter_wh >= self.threshold_wh:
            return "energy"
        if seconds >= self.deadline:
            return "time"
        return None


def forecast(seconds, counter_wh, watts, remaining_kwh, prior=None):
    """Build a budget for one simulated run. Reset prior after a stop."""
    if (
        not all(
            isfinite(v) and v >= 0 for v in (seconds, counter_wh, watts, remaining_kwh)
        )
        or watts <= 200
    ):
        raise ValueError("Expected an active run and finite nonnegative inputs")
    threshold = int(counter_wh + 1000 * remaining_kwh)
    duration = ceil(max(0, threshold - counter_wh) * 3600 * 1.125 / max(800, watts))
    deadline = seconds + duration
    if prior is not None and prior.threshold_wh == threshold:
        deadline = min(deadline, prior.deadline)
    return Budget(threshold, deadline)


def example():
    # A synthetic 1 kW load needs 2 kWh. Updates cease at the start.
    budget = forecast(0, 10000, 1000, 2)
    return dict(
        threshold_wh=budget.threshold_wh,
        backup_seconds=budget.deadline,
        normal_meter_at_7200s=budget.observe(7200, 12000),
        stalled_meter_at_8100s=budget.observe(8100, 10000),
    )

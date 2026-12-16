"""Synthetic slow-charging histories. No hardware or network access."""

import unittest

from demo import charging_history
from estimate import estimate
from projection import project


class ProjectionTests(unittest.TestCase):
    def test_resume_and_forecast(self):
        result = estimate(charging_history(), 62, 36, 0.8, 80)
        for expected in (
            "63.98%",
            "0.032 kWh",
            "Learned 2.000",
            "8.008 kWh",
            "501 min",
        ):
            self.assertIn(expected, result)
        self.assertIn(
            "0.000 kWh (~0 min)", estimate(charging_history(), 62, 36, 0.8, 60)
        )

    def test_no_projection_during_pause(self):
        self.assertEqual(
            estimate(list(charging_history())[:-2], 62, 36, 0.8),
            "Projection unavailable",
        )

    def test_reject_unverified_reconnect(self):
        for index, key, value in [
            (-3, "kwh", 100.975),
            (-3, "kwh", 100.977),
            (-3, "watts", 900),
            (-3, "seconds", 5510),
            (-4, "kwh", 100.976),
        ]:
            with self.subTest(key=key, value=value):
                rows = list(charging_history())
                rows[index][key] = value
                self.assertEqual(estimate(rows, 62, 36, 0.8), "Projection unavailable")

    def test_no_learning_from_broken_or_unlikely_intervals(self):
        for index, key, value in [
            (20, "kwh", "unknown"),
            (20, "watts", 0),
            (60, "measured_percent", 60),
            (60, "measured_percent", 70),
        ]:
            rows = list(charging_history())
            rows[index][key] = value
            self.assertIn("Assumed", estimate(rows, 62, 36, 0.8))

    def test_latest_twenty_weighted_by_wall_energy(self):
        rows = [dict(seconds=0, watts=960, kwh=0)]
        for i in range(1, 22):
            minutes = 120 if i == 21 else 60
            for _ in range(minutes):
                rows.append(
                    dict(seconds=len(rows) * 60, watts=960, kwh=len(rows) * 0.016)
                )
            # First gain is 2.4, then 19 gains of 1.92, then 2.88.
            rows[-1]["measured_percent"] = (
                20 + 2.4 + min(19, i - 1) * 1.92 + (2.88 if i == 21 else 0)
            )
        rows.append(dict(seconds=len(rows) * 60, watts=960, kwh=len(rows) * 0.016))
        self.assertIn(
            "Learned 1.952 points/kWh from 20 intervals", estimate(rows, 20, 36, 0.8)
        )

    def test_long_charge_and_stale_start(self):
        energy = [(t, t / 3600) for t in range(0, 90001, 60)]
        self.assertIsNotNone(project((20, 0), [(0, 960)], energy, 90000))
        self.assertIsNone(project((20, 0), [(0, 0), (89000, 960)], energy, 90000))

    def test_bad_values(self):
        for key, value in [
            ("watts", "nan"),
            ("kwh", "inf"),
            ("measured_percent", 101),
            ("measured_percent", 0),
            ("seconds", -1),
        ]:
            rows = list(charging_history())
            rows[0][key] = value
            with self.assertRaises(ValueError):
                estimate(rows, 62, 36, 0.8)
        with self.assertRaises(ValueError):
            estimate(charging_history(), 62, 36, 0.8, float("nan"))


class OfflineBudgetTests(unittest.TestCase):
    def test_energy_and_stalled_meter(self):
        from outage import forecast

        budget = forecast(0, 10000, 1000, 2)
        self.assertEqual(budget.deadline, 8100)
        self.assertIsNone(budget.observe(7200, 10000))
        self.assertEqual(budget.observe(7200, 12000), "energy")
        self.assertEqual(budget.observe(8100, None), "time")

    def test_refresh_does_not_extend_same_threshold(self):
        from outage import forecast

        first = forecast(0, 10000, 1000, 2)
        self.assertEqual(forecast(60, 10000, 1000, 2, first), first)
        self.assertLess(forecast(3600, 11000, 1000, 1, first).deadline, first.deadline)
        with self.assertRaises(ValueError):
            forecast(0, 0, 0, 1)

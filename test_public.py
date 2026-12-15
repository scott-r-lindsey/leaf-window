import unittest
import demo, doctor, estimate, monitor
from projection import project


class PublicTests(unittest.TestCase):
    def test_demo(self):
        result = demo.example(15, 30)
        self.assertEqual(result["reads_without_hint"], [])
        self.assertEqual(result["reads_with_hint"], [21.2, 32.4, 43.6])
        self.assertEqual(result["projected_percent"], 64.13)
        self.assertIsNone(result["interrupted_projection"])
        self.assertEqual(result["first_minute"], "Calibrating")

    def test_projection(self):
        for energy in (
            [(0, 1), (60, 0.1)],
            [(0, 1), (120, 1.01)],
            [(0, 1), (60, 2)],
            [(0, 1), (60, None)],
        ):
            self.assertIsNone(project((50, 0), [(0, 960)], energy, 120))
        rows = [
            dict(seconds=0, watts=960, kwh=2),
            dict(seconds=60, watts=960, kwh=2.016),
        ]
        self.assertIn("50.04%", estimate.estimate(rows, 50, 32, 0.8))
        with self.assertRaises(ValueError):
            estimate.estimate(rows[::-1], 50, 32, 0.8)
        with self.assertRaises(ValueError):
            estimate.estimate(rows, 50, 0, 0.8)

    def test_config(self):
        with self.assertRaises(ValueError):
            doctor.validate({})
        self.assertEqual(monitor.CONFIG["state_topic"], monitor.STATE)
        self.assertEqual(monitor.CONFIG["json_attributes_topic"], monitor.STATE)

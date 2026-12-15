import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch

from adaptive import Schedule, connected
from read_soc import Adapter
from test_soc import SAMPLE


class TestSchedule(unittest.TestCase):
    def test_voltage_edge(self):
        s = Schedule()
        for _ in range(5):
            s.result(0, 13.3, None)
        self.assertFalse(s.ready(12, 13.5))
        self.assertTrue(s.ready(12, 13.6))

    def test_charging_backoff(self):
        s = Schedule()
        for n, delay in enumerate([4, 10, 25, 60, 120, 120]):
            self.assertEqual(s.result(n * 200, 14, None), delay)
            self.assertFalse(s.ready(n * 200 + delay - 1, 14.1))
            self.assertTrue(s.ready(n * 200 + delay, 14))
        self.assertFalse(s.ready(1005, 14.5))
        self.assertTrue(s.ready(1012, 14.5))
        self.assertEqual(s.result(1014, 14.5, 0), 10)
        self.assertEqual(s.result(1026, 14.5, None), 4)
        s.clear()
        self.assertTrue(s.ready(1027, 14))


class TestSessions(unittest.IsolatedAsyncioTestCase):
    async def test_malformed_reply_requires_setup(self):
        a = Adapter(AsyncMock(return_value=SAMPLE[:24]))
        a.configured = True
        self.assertIsNone(await a.battery())
        self.assertFalse(a.configured)
        with self.assertRaises(RuntimeError):
            await a.battery()

    async def test_reuse(self):
        ask = AsyncMock(return_value="OK")
        a = Adapter(ask)
        await a.setup()
        self.assertEqual(ask.await_count, 12)
        await a.setup()
        ask.side_effect = ["NO DATA", SAMPLE]
        self.assertIsNone(await a.battery())
        self.assertEqual(await a.battery(), 54.8845)
        self.assertEqual(ask.await_count, 14)

    async def test_wake(self):
        a = Mock(configured=False)
        a.ask = AsyncMock(
            side_effect=["12.1V", "?", "14.1V", "12.2V", "14.0V", "14.0V"]
        )

        async def setup():
            a.configured = True

        a.setup = AsyncMock(side_effect=setup)
        a.battery = AsyncMock(return_value=45)
        stop = asyncio.Event()

        def record(pct):
            self.assertEqual(pct, 45)
            self.assertEqual(a.ask.await_count, 5)
            stop.set()

        with patch("adaptive.wait", new_callable=AsyncMock):
            await connected(a, Schedule(), record, stop)
        a.setup.assert_awaited_once()
        a.battery.assert_awaited_once()


class TestShortWindow(unittest.IsolatedAsyncioTestCase):
    async def test_thirty_seconds_while_backed_off(self):
        # Simulate a charging car waking for 30 seconds during the 120s backoff.
        clock = 0
        policy = Schedule()
        for _ in range(5):
            policy.result(0, 13.1, None)
        stop = asyncio.Event()
        readings = []

        async def advance(event, seconds):
            nonlocal clock
            clock += seconds
            if clock >= 60:
                event.set()

        async def ask(command):
            if command == "ATRV":
                return "14.1V" if 7 <= clock < 37 else "13.1V"
            self.assertEqual(command, "2101")
            return SAMPLE if 7 <= clock < 37 else "NO DATA"

        adapter = Adapter(ask)
        adapter.configured = True
        with patch("adaptive.wait", advance), patch("adaptive.time") as timer:
            timer.monotonic.side_effect = lambda: clock
            await connected(
                adapter, policy, lambda pct: readings.append((clock, pct)), stop
            )
        self.assertEqual(readings, [(12, 54.8845), (22, 54.8845), (32, 54.8845)])

    async def test_parked_session_releases_without_battery_request(self):
        clock = 0

        async def advance(event, seconds):
            nonlocal clock
            clock += seconds
            if clock > 36:
                self.fail("Parked session did not release")

        adapter = Mock()
        adapter.ask = AsyncMock(return_value="12.5V")
        with patch("adaptive.wait", advance), patch("adaptive.time") as timer:
            timer.monotonic.side_effect = lambda: clock
            await connected(adapter, Schedule(), Mock(), asyncio.Event())
        self.assertEqual(clock, 30)
        adapter.battery.assert_not_called()

    async def test_unchanged_voltage_during_charging(self):
        # Place a 30-second wake at every offset of a 120-second backoff.
        for offset in range(1, 121):
            policy = Schedule()
            for _ in range(5):
                policy.result(0, 13.1, None)
            self.assertFalse(policy.ready(20, 13.1, False))
            clock = 0
            stop = asyncio.Event()
            readings = []

            async def advance(event, seconds):
                nonlocal clock
                clock += seconds
                if clock >= offset + 30:
                    event.set()

            async def ask(command):
                nonlocal clock
                if command == "ATRV":
                    clock += 0.4
                    return "13.1V"
                self.assertEqual(command, "2101")
                clock += 1.2
                return SAMPLE if offset <= clock < offset + 30 else "NO DATA"

            adapter = Adapter(ask)
            adapter.configured = True
            with patch("adaptive.wait", advance), patch("adaptive.time") as timer:
                timer.monotonic.side_effect = lambda: clock
                await connected(adapter, policy, readings.append, stop, lambda: True)
            self.assertIn(54.8845, readings)

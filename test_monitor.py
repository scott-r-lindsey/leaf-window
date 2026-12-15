import datetime as dt
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
import monitor, read_soc


class TestMonitor(unittest.TestCase):
    def test_voltage(self):
        for s in ["12.6V", "12.9V", "?", "NO DATA", "17V", ""]:
            self.assertFalse(read_soc.powered(s))
        self.assertTrue(read_soc.powered("14.5V\r\r>"))

    def test_invalid(self):
        for v in [-1, 101, float("nan")]:
            with self.assertRaises(ValueError):
                monitor.sample(v, dt.datetime.now(dt.timezone.utc))
        with self.assertRaises(ValueError):
            monitor.sample(55, dt.datetime.now())


class TestDelivery(unittest.IsolatedAsyncioTestCase):
    async def test_outage(self):
        with tempfile.TemporaryDirectory() as d, patch("monitor.publish") as pub:
            box = monitor.Outbox(Path(d))
            await box.deliver()
            pub.assert_called_once_with(None)
            box.record(55.125)
            pub.side_effect = TimeoutError()
            with self.assertRaises(TimeoutError):
                await box.deliver()
            value = pub.call_args.args[0]
            self.assertEqual(value["percent"], 55.125)
            self.assertTrue(box.pending.exists())
            pub.side_effect = None
            await box.deliver()
            pub.assert_called_with(value)
            self.assertFalse(box.pending.exists())

    async def test_replace_during_publish(self):
        with tempfile.TemporaryDirectory() as d:
            box = monitor.Outbox(Path(d))
            box.record(51)

            async def deliver(fn, val):
                box.record(52)

            with patch("asyncio.to_thread", deliver):
                await box.deliver()
            self.assertIn('"percent": 52', box.pending.read_text())


class TestArrival(unittest.IsolatedAsyncioTestCase):
    async def test_find(self):
        import sys
        from unittest.mock import Mock

        fake = Mock()
        fake.BleakScanner.find_device_by_address = AsyncMock(return_value=None)
        with patch.dict(sys.modules, bleak=fake), patch.dict(
            "os.environ", LEAF_BLE_ADDRESS="test", LEAF_CONTROLLER="hci1"
        ):
            self.assertIsNone(await read_soc.find(15))
            fake.BleakScanner.find_device_by_address.assert_awaited_once_with(
                "TEST", timeout=15, bluez={"adapter": "hci1"}
            )
            fake.BleakClient.assert_not_called()


class TestChargeHint(unittest.TestCase):
    def test_freshness(self):
        active = b'{"active":true,"at":100}'
        hint = monitor.Charging()
        with patch("monitor.time.time", return_value=101) as clock:
            for bad in (
                b"garbage",
                b'{"active":"true","at":101}',
                b'{"active":true,"at":150}',
                b"[]",
            ):
                hint.update(bad)
                self.assertFalse(hint())
            hint.update(active, True)
            self.assertFalse(hint())
            hint.update(active)
            self.assertTrue(hint())
            hint.update(b'{"active":false,"at":101}')
            self.assertFalse(hint())
            hint.update(active)
            clock.return_value = 146
            self.assertFalse(hint())
            hint.update(active)
            self.assertFalse(hint())

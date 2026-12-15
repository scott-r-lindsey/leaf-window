"""Construct a synthetic payload. No vehicle recording is needed."""

import unittest
from read_soc import decode


def synthetic(raw=548845):
    data = bytearray(51)
    data[31:34] = raw.to_bytes(3, "big")
    rows = [bytes.fromhex("10 35 61 01") + data[:4]]
    tail = data[4:] + bytes(2)
    for i in range(7):
        rows.append(bytes([0x21 + i]) + tail[i * 7 : i * 7 + 7])
    return "\r".join("7BB " + row.hex(" ").upper() for row in rows) + "\r>"


SAMPLE = synthetic()


class TestBattery(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(decode(SAMPLE), 54.8845)
        self.assertEqual(decode(synthetic(0)), 0)
        self.assertEqual(decode(synthetic(1000000)), 100)

    def test_reject(self):
        for bad in (
            "NO DATA",
            SAMPLE[:24],
            SAMPLE.replace("7BB 25", "7BB 24"),
            SAMPLE.replace("10 35", "10 29"),
            synthetic(1000001),
            SAMPLE.replace("61 01", "61 02"),
            SAMPLE + SAMPLE,
        ):
            with self.assertRaises(ValueError):
                decode(bad)

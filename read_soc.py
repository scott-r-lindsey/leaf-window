"""Read-only Leaf battery session. Set LEAF_BLE_ADDRESS privately before running."""

import os
import re
import asyncio
import time
from contextlib import asynccontextmanager


def decode(s):
    frames = [
        bytes.fromhex(line.strip()[3:])
        for line in s.splitlines()
        if line.strip().startswith("7BB ")
    ]
    if (
        len(frames) != 8
        or any(len(f) != 8 for f in frames)
        or frames[0][:4] != bytes.fromhex("10 35 61 01")
        or [f[0] for f in frames[1:]] != list(range(33, 40))
    ):
        raise ValueError("Incomplete or unexpected battery reply")
    data = (frames[0][4:] + b"".join(f[1:] for f in frames[1:]))[:51]
    pct = int.from_bytes(data[31:34], "big") / 10000
    if not 0 <= pct <= 100:
        raise ValueError("invalid SOC")
    return pct


def controller():
    return os.getenv("LEAF_CONTROLLER", "hci0")


def voltage(reply):
    # Adapter supply voltage is only a heuristic. Fail closed on missing data.
    match = re.fullmatch(r"(\d{1,2}(?:\.\d+)?)V", reply.strip(" \r\n>"))
    return float(match[1]) if match else None


def powered(reply):
    volts = voltage(reply)
    return volts is not None and 13.0 <= volts <= 16.0


def timing(stage, start):
    print(f"{stage} {time.monotonic()-start:.2f}s")


async def find(timeout):
    from bleak import BleakScanner

    return await BleakScanner.find_device_by_address(
        os.environ["LEAF_BLE_ADDRESS"].upper(),
        timeout=timeout,
        bluez={"adapter": controller()},
    )


class Adapter:
    def __init__(self, ask):
        self.ask = ask
        self.configured = False

    async def setup(self):
        if self.configured:
            return
        start = time.monotonic()
        for cmd in (
            "ATL0",
            "ATS1",
            "ATH1",
            "ATSP6",
            "ATCAF1",
            "ATCFC1",
            "ATSH79B",
            "ATCRA7BB",
            "ATFCSH79B",
            "ATFCSD300000",
            "ATFCSM1",
            "ATST64",
        ):
            if "OK" not in await self.ask(cmd):
                raise RuntimeError("Adapter setup failed")
        timing("Setup", start)
        self.configured = True

    async def battery(self):
        if not self.configured:
            raise RuntimeError("Adapter not configured")
        start = time.monotonic()
        reply = await self.ask("2101")
        timing("Battery reply", start)
        if "NO DATA" in reply:
            return None
        try:
            return decode(reply)
        except ValueError:
            # Some adapters return a short status in place of a data frame.
            # Never publish it or let it trigger a reconnect/request loop.
            status = next(
                (
                    s
                    for s in (
                        "CAN ERROR",
                        "STOPPED",
                        "UNABLE TO CONNECT",
                        "BUS ERROR",
                        "?",
                    )
                    if s in reply
                ),
                "invalid frame",
            )
            print("Rejected battery reply", status)
            self.configured = False
            return None


@asynccontextmanager
async def session(d):
    from bleak import BleakClient

    start = time.monotonic()
    async with BleakClient(d, timeout=20) as c:
        timing("Connected", start)
        ch = c.services.get_characteristic("0000ffe1-0000-1000-8000-00805f9b34fb")
        buf = bytearray()
        done = asyncio.Event()

        def rx(_, data):
            buf.extend(data)
            if b">" in buf:
                done.set()

        start = time.monotonic()
        await asyncio.wait_for(c.start_notify(ch, rx), 8)
        timing("Notifications", start)

        async def ask(cmd):
            buf.clear()
            done.clear()
            await asyncio.wait_for(
                c.write_gatt_char(ch, (cmd + "\r").encode(), response=True), 5
            )
            try:
                await asyncio.wait_for(done.wait(), 4)
            except asyncio.TimeoutError:
                raise TimeoutError("adapter prompt missing")
            s = buf.decode("ascii", "replace").strip()

            return s

        try:
            if "ELM327" not in await ask("ATI"):
                raise RuntimeError("Unexpected adapter")
            if "OK" not in await ask("ATE0"):
                raise RuntimeError("Adapter setup failed")
            yield Adapter(ask)
        finally:
            if c.is_connected:
                await ask("ATD")


async def run():
    from doctor import validate

    validate(os.environ, bluetooth_only=True)
    device = await find(10)
    if device is None:
        raise RuntimeError("adapter not seen")
    async with session(device) as adapter:
        if not powered(await adapter.ask("ATRV")):
            raise SystemExit("Idle or unknown supply voltage")
        await adapter.setup()
        if not powered(await adapter.ask("ATRV")):
            raise RuntimeError("Supply changed during setup")
        pct = await adapter.battery()
        if pct is None:
            raise SystemExit("No valid battery sample")
        print(f"BMS SOC {pct:.4f}%")


if __name__ == "__main__":
    asyncio.run(run())

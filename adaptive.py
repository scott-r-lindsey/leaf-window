"""Scheduling and session lifecycle for one Bluetooth reader."""

import asyncio
import time
import read_soc


class Schedule:
    def __init__(self):
        self.clear()

    def clear(self):
        self.misses = 0
        self.due = 0
        self.reference = None
        self.last_attempt = -1000

    def deadline(self, charging):
        if charging and self.misses:
            return min(self.due, self.last_attempt + 20)
        return self.due

    def ready(self, now, volts, charging=False):
        # A supply change can signal wake even if charging kept voltage high.
        if (
            self.misses
            and round(abs(volts - self.reference), 6) >= 0.3
            and now - self.last_attempt >= 10
        ):
            self.misses = 0
            self.due = now
        return now >= self.deadline(charging)

    def result(self, now, volts, pct):
        self.last_attempt = now
        self.reference = volts
        if pct is not None:
            self.misses = 0
            delay = 10
        else:
            self.misses = min(5, self.misses + 1)
            delay = (4, 10, 25, 60, 120)[self.misses - 1]
        self.due = now + delay
        return delay


async def connected(adapter, schedule, record, stop, charging=lambda: False):
    idle_since = None
    while not stop.is_set():
        start = time.monotonic()
        raw = await adapter.ask("ATRV")
        now = time.monotonic()
        volts = read_soc.voltage(raw)
        if not read_soc.powered(raw):
            if idle_since is None:
                print("Idle or unknown supply. Battery requests paused.")
                idle_since = now
            if volts is not None and volts < 13:
                schedule.clear()
            if now - idle_since >= 30:
                return
        else:
            if idle_since is not None:
                print("Supply recovered")
            idle_since = None
            if schedule.ready(now, volts, charging()):
                print(f"Supply {volts:.1f}V in {now-start:.2f}s")
                if not adapter.configured:
                    await adapter.setup()
                    # Supply may have dropped during the initial setup.
                    continue
                if stop.is_set():
                    return
                pct = await adapter.battery()
                schedule.result(time.monotonic(), volts, pct)
                delay = schedule.deadline(charging()) - schedule.last_attempt
                if pct is None:
                    print(f"NO DATA. Next battery check in {delay}s")
                else:
                    record(pct)
        # Voltage only between reads. Do not let the sleep drift past a due read.
        delay = (
            6
            if idle_since is not None
            else min(6, max(0.2, schedule.deadline(charging()) - time.monotonic()))
        )
        await wait(stop, delay)


async def wait(stop, delay):
    try:
        await asyncio.wait_for(stop.wait(), delay)
    except TimeoutError:
        pass


async def watch(record, stop, charging=lambda: False):
    schedule = Schedule()
    failures = 0
    while not stop.is_set():
        try:
            start = time.monotonic()
            device = await asyncio.wait_for(read_soc.find(15), 20)
            if device is None:
                schedule.clear()
                if not failures:
                    print("Listening for returning adapter")
                failures = 1
                continue
            if stop.is_set():
                break
            read_soc.timing("Adapter visible", start)
            async with read_soc.session(device) as adapter:
                await connected(adapter, schedule, record, stop, charging)
            failures = 0
            await wait(stop, 15)
        except Exception as exc:
            failures = min(6, failures + 1)
            delay = min(60, 2**failures)
            print("Session ended", type(exc).__name__, f"rescan in {delay}s")
            await wait(stop, delay)

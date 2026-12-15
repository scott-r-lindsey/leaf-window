# From a clone to a checked reading

Use one prompt at a time. You decide when to cross from simulation to your own hardware. The prompts work with an agent that can inspect this checkout and run commands. A plain chat assistant can explain the files while you run the commands.

## 1. Establish a baseline

> Stay local. Read AGENTS.md, README.md and docs/field-notes.md. Run the demo with the default window and an eight-second window, then run the tests. Trace one synthetic reading from test_soc.synthetic through read_soc.decode and monitor.sample. Show me where the timestamp comes from and when an estimate is refused. Stop before network or hardware access.

Look for a valid synthetic result, successful tests and a clear distinction between a Bluetooth connection and a valid battery reply. Ask for a failing test before changing code.

## 2. Match the hardware

> Compare my car model year, replacement pack year if known, adapter make and transport, Pi platform and meter update interval to the documented profile. Make a table of confirmed, unknown and incompatible items. Identify what I can verify privately. Do not scan or change anything.

The biggest fork is adapter transport. A BLE UART, Bluetooth Classic serial link, Wi-Fi adapter and USB adapter require different transports. This repo provides only the first one. An agent should explain uncertainty rather than promise support.

## 3. Prepare the Pi

> On my authorized Pi, run only the offline checks in doctor.py. Show a redacted readiness summary. Review deploy/install.sh and the systemd unit for paths, permissions, privilege changes and rollback. Explain which files I must fill privately. Wait for approval before installing or starting anything.

Use [setup.md](setup.md). A passing doctor check cannot establish radio range, adapter compatibility or broker access. Never paste your environment file into chat.

## 4. Prove one reading

> The car is parked and I have approved one battery check. Confirm the background reader and phone app are disconnected. Use the one-shot instructions in docs/setup.md. Report success, no data or unsupported response. Do not retry automatically or change diagnostic commands. Compare with my dashboard reading and explain plausible differences.

If it fails, isolate the first failing stage using [field notes](field-notes.md). A dashboard percentage and a battery controller percentage may use different scales. Do not force them to match.

## 5. Supervise a short-window trial

> After I approve the service, verify MQTT discovery and the measured_at attribute. Plan a supervised short wake. Report elapsed discovery and setup times, accepted sample count, interval between readings and whether the meter hint stayed fresh. Compare with demo.py using the same window length. Omit exact timestamps and all identifying data. Stop on repeated bus errors or unexpected behavior.

A missed wake is useful evidence. Do not disable validation, increase traffic indefinitely or invent missing values.

## 6. Hand off your results

> Write a short compatibility note from the template below. Separate simulated behavior from real observations. Show me the sanitized draft before posting anything.

```text
Car model year / battery generation (if known)
Adapter model / BLE transport / reader OS
Project revision and offline tests
One-shot outcome and approximate dashboard comparison
Awake duration / number of valid readings / longest gap
Meter hint enabled, unavailable or absent
Observed sleep or auxiliary battery concerns
What remains unknown
```

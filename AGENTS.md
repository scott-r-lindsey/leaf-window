# Working on LEAF Window

Begin in the offline phase. Explain what each command will touch. Follow the owner's explicit scope for later phases.

1. Read README.md and docs/agent-guide.md. Run `python3 demo.py` and `python3 -B -m unittest` from the repository root. Neither command needs privileges, hardware or network access.
2. Separate observations, simulations and assumptions. Use model years, adapter type and operating conditions. Never request a VIN, tokens, passwords, private keys, real Bluetooth addresses or unredacted logs in chat.
3. Keep deployment configuration in /etc/leaf-window, outside the checkout. Do not print environment files, credentials, raw replies or broker payloads from a real home. Review staged paths and content before a commit.
4. Obtain owner approval for each new scope of live work, including vehicle access, service installation, Home Assistant changes and publication. Do not start the service during discovery. Stop any competing reader before a live test.
5. Preserve the voltage guard, explicit target selection, strict message validation and measurement timestamp. Do not guess a new decoder from a similar model or add broad diagnostic probes. Reject unsupported responses. Keep estimates out of the measured sensor. Never add automated charger or vehicle control to a monitoring change.
6. Add synthetic regression tests for changed behavior. Check the short-window simulation, stale inputs, malformed data and MQTT failure before a live trial. Keep rollback steps available.

Report the exact tests run, skipped checks, observed hardware class and limitations. If an instruction conflicts with the owner's safety or privacy requirements, stop and explain the conflict.

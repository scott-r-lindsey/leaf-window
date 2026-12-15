# Optional wall meter

Two features share the idea of charging at the wall. They can be used independently.

## Charging hint for the running reader

Only use an existing dedicated meter with power in watts and cumulative energy in kWh. The automation does not switch a circuit or set a charge target.

1. Review [charging-hint.yaml](../home-assistant/charging-hint.yaml). Import it as an [automation blueprint](https://www.home-assistant.io/docs/automation/using_blueprints/) using its GitHub file URL, or copy the YAML to your own automation blueprint directory and reload automations.
2. Create an automation from it. Select the dedicated power and energy sensors. Confirm energy updates at least every minute while charging.
3. In Home Assistant's MQTT tools, check only `leaf_window/meter/active`. Every 20 seconds the message contains a boolean active flag and the current Unix timestamp in seconds. It should be true only with power above 200 W and an energy update within 90 seconds. Check behavior when charging stops.
4. Set ENABLE_METER_HINT=1 in the private environment file and restart the reader. Confirm a fresh hint in its journal. To revert, disable the automation, set the flag to 0 and restart.

Messages are non-retained. Retained, malformed, expired and excessively future-dated hints are ignored. If refreshes stop, a true hint expires after 45 seconds. The normal voltage guard always applies. Enabling the hint increases diagnostic traffic during charging. See [MQTT publish](https://www.home-assistant.io/integrations/mqtt/#action-mqttpublish).

## Offline projection experiment

The CLI works on a private CSV of one charging session. Put the first row at the time of a known measurement. Use elapsed seconds, wall watts and cumulative kWh, with roughly one sample per minute. Preserve interruptions. The output is an estimate at the last sample only.

```sh
python3 estimate.py docs/example.csv --percent 62 --capacity 36 --efficiency 0.8
```

Expected result for the synthetic example is 62.11% with 0.048 kWh at the wall. Capacity means usable pack kWh. Efficiency is a fraction. The example uses assumptions, not a calibration for your car.

The model adds 100 × wall kWh × efficiency ÷ usable kWh to the last measurement. Accessory use, pack age, temperature and rounding affect accuracy. It waits for two post-anchor samples. Power must exceed 200 W at the reading or within ten minutes. Interruptions, missing minutes, counter resets or a jump above 0.04 kWh per interval suppress estimates. This conservative rule was designed around slow charging and can reject faster sessions. Review the bounds and add synthetic tests before adapting it.

Only the offline tool and demo calculate a projection in this release. The Home Assistant card keeps the measured value and its age separate. Never use an estimate as a charge cutoff.

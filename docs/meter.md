# Optional wall meter

Two features share the idea of charging at the wall. They can be used independently.

## Charging hint for the running reader

Only use an existing dedicated meter with power in watts and cumulative energy in kWh. The automation does not switch a circuit or set a charge target.

1. Review [charging-hint.yaml](../home-assistant/charging-hint.yaml). Import it as an [automation blueprint](https://www.home-assistant.io/docs/automation/using_blueprints/) using its GitHub file URL, or copy the YAML to your own automation blueprint directory and reload automations.
2. Create an automation from it. Select the dedicated power and energy sensors. Confirm energy updates at least every minute while charging.
3. In Home Assistant's MQTT tools, check only `leaf_window/meter/active`. Every 20 seconds the message contains a boolean active flag and the current Unix timestamp in seconds. It should be true only with power above 200 W and an energy update within 90 seconds. Check behavior when charging stops.
4. Set ENABLE_METER_HINT=1 in the private environment file and restart the reader. Confirm a fresh hint in its journal. To revert, disable the automation, set the flag to 0 and restart.

Messages are non-retained. Retained, malformed, expired and excessively future-dated hints are ignored. If refreshes stop, a true hint expires after 45 seconds. The normal voltage guard always applies. Enabling the hint increases diagnostic traffic during charging. See [MQTT publish](https://www.home-assistant.io/integrations/mqtt/#action-mqttpublish).

## Replay charging history offline

A parked car can stay silent throughout a charge. Start with a verified battery reading and a dedicated meter. The estimate uses the difference between the current cumulative wall energy and the counter at that reading. The meter cannot detect driving, charging elsewhere or another load. Start a new history if you cannot account for what happened between readings.

Run this synthetic example locally with Python 3.11 or newer.

```sh
python3 estimate.py docs/example.csv --percent 62 --capacity 36 --efficiency 0.8 --target 80
```

The last sample gives **62.11% projected** from 0.048 wall kWh. Without calibration the tool assumes 100 × efficiency ÷ usable pack kWh, or 2.222 percentage points per kWh here. The optional target adds estimated kWh and minutes at the last observed power. Neither the target nor the estimate is sent anywhere.

### Prepare a private CSV

Keep your file outside the checkout. Use the same meter throughout. The first three columns still work on their own. Add the fourth to teach the model from later measurements.

```csv
seconds,watts,kwh,measured_percent
0,0,100,62
1800,960,100,
1860,960,100.016,
1920,0,100.032,
1980,unavailable,unavailable,
1982,0,100.032,
2400,960,100.032,
2460,960,100.048,
```

- Start at second zero with the reading supplied to `--percent`. Use strictly increasing whole seconds. Include power transitions and a cumulative kWh sample at least once a minute while charging. Unchanged idle periods can be sparse.
- Enter a percentage only on the row of a new verified measurement. Leave other cells empty. Repeating a retained value would restart the estimate. The latest measurement always replaces the starting point, even if the preceding interval cannot teach the model.
- Preserve missing data as `unknown` or `unavailable`. A paired interruption of up to five seconds is accepted only with zero watts and exactly equal energy on both sides. Missing active data, counter resets and jumps above 0.04 kWh per sample invalidate the projection. These limits suit slow charging and can reject faster equipment.
- Each start or restart must be within 24 hours of the latest measurement. A continuous charge can run longer. The projection pauses at 200 W or below. After a restart the tool counts earlier metered runs since the measurement. “Calibrating” means it is waiting for two active samples. Learning requires separate verified readings.

### How learning works

Run `python3 demo.py` to replay a synthetic example. A rise from 62.00% to 63.92% over 0.96 wall kWh teaches a gain of 2.00 points per kWh. Two later runs add 0.032 kWh in total. The estimate reaches 63.98%, leaving about 8.008 kWh to 80% at that rate.

The tool compares consecutive measurements. A qualifying pair spans at least 20 minutes, one continuous run, at least 0.75 kWh and a gain of at least one percentage point. Charging must start within an hour of the first reading and still be active or have ended within 30 minutes of the next reading. Only gains of 1.4 to 3.0 points per kWh qualify. Those filters are assumptions for this experiment.

The model divides total percentage gain by total wall energy across the latest 20 qualifying intervals. Each invocation rebuilds the model from your CSV. To return to the assumed rate, omit the optional measurement column and start at a fresh reading. No calibration file or service changes are needed.

Temperature, charging losses, accessories and battery condition affect accuracy. Keep estimates separate from the measured Home Assistant sensor and use independent charging protections. The offline tool has no relay or vehicle control.

## Simulate loss of updates

The demo also runs [an offline budget comparison](../outage.py). A synthetic 1 kW load needs another 2 kWh. Starting from 10,000 Wh on the cumulative counter gives a threshold of 12,000 Wh. After updates cease, a working meter reaches the threshold in 7,200 seconds. If the counter stalls, the backup time expires at 8,100 seconds.

The example adds 12.5% to the time estimate and uses a minimum of 800 W for that calculation to limit the effect of startup dips. Refreshing the same threshold can only shorten the deadline. A changed threshold starts a new calculation. These are illustrative assumptions. The simulation compares supplied numbers only. It has no clock, background process, device connection or ability to stop a charger.

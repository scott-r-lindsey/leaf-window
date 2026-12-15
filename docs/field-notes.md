# What we learned in the driveway

## Compatibility

One 2013 LEAF with a replacement 2018 battery produced validated readings using this approach. The portable repository uses the same battery layout and timing policy with a new installation layout, synthetic fixtures and generic configuration. That field result does not establish support for all cars, packs, dongles or operating systems.

The transport expects an ELM327-compatible BLE serial adapter with a writable, notifying FFE1 characteristic. The reader checks the adapter identity, configures the session and requests battery data. It expects an eight-part 7BB response with the declared length, reply prefix and sequence checked by read_soc.decode. The state of charge is decoded from a three-byte field. See the independent [OVMS Nissan LEAF implementation](https://github.com/openvehicles/Open-Vehicle-Monitoring-System-3/blob/master/vehicle/OVMS.V3/components/vehicle_nissanleaf/src/vehicle_nissanleaf.cpp) for protocol context. No OVMS code or recorded vehicle payload is bundled.

## Why a two-minute timer missed starts

When the car was parked, the adapter often stayed visible and returned NO DATA. A longer scan ended immediately on detection. It did nothing to fill the gap before the next scheduled check. During one powered-on trial, adapter supply stayed nearly flat. A voltage-only trigger could miss the entire window.

The reader now scans again after each empty 15-second search, reuses a connection and checks supply roughly every six seconds while connected. It accepts only 13–16 V as a heuristic. After around 30 seconds of idle or invalid supply, it releases Bluetooth for 15 seconds. These choices reduce some activity but still consume power. Check your own vehicle's sleep behavior and auxiliary battery before leaving it unattended.

A valid reading starts a 10-second delay. Consecutive misses wait 4, 10, 25, 60 and then 120 seconds. A supply change of at least 0.3 V can shorten the wait after ten seconds. A fresh optional meter hint caps retry delays at 20 seconds. Add command time, setup and radio delays to all figures. No minimum capture rate is guaranteed.

On the reference car, a metered charging trial yielded ten real measurements in about 103 seconds. This is a field observation from one session. The 120-offset unit test is a simulation of an already connected reader with fixed exchange times. A sample can still be missed.

## Troubleshooting by stage

| Observation | Next check |
| --- | --- |
| Waiting for synchronization | Check timesyncd and the synchronization marker with doctor.py. |
| Listening for returning adapter | Confirm the selected radio, BLE transport, range, address stability and phone disconnection. |
| Connected but no notifications | Verify the adapter documentation for FFE1 and acknowledged writes. |
| Idle or unknown supply | The voltage guard paused battery queries. Do not bypass it. |
| NO DATA while charging | The controller can be asleep even with a powered adapter. Try the supervised parked check during a normal awake period. |
| Rejected battery reply | Incomplete or unsupported replies are discarded. Stop and investigate repeated bus errors. Preserve the original validator. |
| Measured but not published | Check broker DNS, CA trust, time and topic permissions. Only the newest unsent reading is kept in pending.json with its original timestamp. |
| Published but missing in Home Assistant | Check discovery prefix, broker permissions and the entity registry. Check measured_at before assuming a retained state is current. |
| Phone can no longer connect | Stop the service and allow Bluetooth to disconnect. Only one reader should use the adapter at a time. |

Do not publish a raw log, vehicle response or a screenshot that identifies your location or hardware. Describe the stage and timing in relative seconds.

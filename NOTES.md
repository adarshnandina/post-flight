# Notes

Topics found in logs, assumptions, and threshold sources. Written against the fixtures in
`backend/tests/fixtures/` (from the PX4/pyulog repo `test/` folder).

## Fixtures

| File | Firmware | Use |
| --- | --- | --- |
| `sample.ulg` | old PX4 (2017-era, hw `AUAV_X21`), ~69 s | Has attitude, attitude setpoint, local position, vehicle_status, sensor_combined. **No** `battery_status`, GPS, or `vehicle_imu_status` -> exercises "unavailable". 4 ERROR log messages. |
| `sample_logging_tagged_and_default_params.ulg` | PX4 v1.13.0 SITL, ~11 s | Has `battery_status`, `vehicle_gps_position`/`sensor_gps`, `vehicle_imu_status`, `vehicle_status`, many multi-instance topics. |

## Topics and fields actually present (verified, not assumed)

| Need | Topic used | Fields | Notes |
| --- | --- | --- | --- |
| Attitude | `vehicle_attitude` | `q[0..3]` (w,x,y,z) | both logs |
| Attitude target | `vehicle_attitude_setpoint` | `q_d[0..3]` | both logs; has different timestamps -> zero-order hold onto attitude times |
| Altitude | `vehicle_local_position` | `z` (NED, negated) | both logs; fallback `vehicle_global_position.alt` not present in either fixture |
| Battery | `battery_status` | `voltage_v`, `current_a`, `remaining`, `cell_count` | SITL only. `voltage_cell_v[*]` are all 0 in SITL, `current_a` is -1 (not measured) |
| GPS | `vehicle_gps_position` (fallback `sensor_gps`) | `lat`, `lon` (int32 x1e7), `fix_type`, `satellites_used`, `time_utc_usec` | SITL only |
| Vehicle state | `vehicle_status` | `arming_state`, `nav_state`, `failsafe`, `system_type` | both logs |
| Vibration | `vehicle_imu_status` | `accel_vibration_metric`, `gyro_vibration_metric` | SITL only; old log has `sensor_combined.accelerometer_m_s2[0..2]` for the fallback |
| Log messages | pyulog `logged_messages` | level, timestamp, message | |

## Assumptions

1. **Time zero** is pyulog's `start_timestamp`. Some samples can sit slightly before it (e.g. -0.008 s), so times can be marginally negative.
2. **Multi-instance topics:** instance 0 only (`multi_id == 0`).
3. **Vehicle name** is `sys_name` (always "PX4" here) plus a name for `vehicle_status.system_type` (MAV_TYPE) when known, e.g. "PX4 quadrotor".
4. **Firmware version** is decoded from `ver_sw_release` (`v1.13.0 (sha)`) when present, otherwise the short git hash.
5. **Start time (UTC)** is derived from the first GPS sample with a 3D fix and `time_utc_usec`; `null` when there is no GPS. `time_ref_utc` in the logs is 0, so it is not used.
6. **GPS scaling:** values with magnitude > 360 are treated as degrees x1e7. GPS samples at exactly (0, 0) are dropped from the series (no position yet).
7. **Downsampling** keeps the min and max of every column per bucket and shares the resulting index set across all columns of a series, so attitude (6 channels) ends up with coarser buckets than single-channel series. Bucket count shrinks until the union fits in 2,000 points.
8. **Attitude setpoint** missing -> `available: true` for attitude with empty `*_sp` arrays. Setpoint samples before the first setpoint are `null`.
9. **Armed value:** `arming_state == 2` is armed in both the old (INIT=0, STANDBY=1, ARMED=2) and new (DISARMED=1, ARMED=2) enums.
10. **Upload errors:** non-ULog -> 400; over 50 MB -> 413 (lowered from 200 MB for the public demo).
11. **Python:** `requires-python >=3.11`; developed locally on 3.12, CI runs 3.11.

## Health-check assumptions

1. **Armed-only evaluation** uses `vehicle_status.arming_state == 2`. If arming state is not logged, or the vehicle never arms in the log (true for both fixtures), the whole log is checked and the summary says so.
2. **Battery sag** uses a *trailing* 5 s median (samples from t-5 s to t). Per-cell voltage is `voltage_v / cell_count` because `voltage_cell_v[*]` is 0 in the SITL fixture; the per-cell rules are skipped when `cell_count` is 0 or missing. Samples with a non-finite or <= 1 V reading are treated as "not measured".
3. **Vibration** uses `vehicle_imu_status.accel_vibration_metric` (instance 0); fallback is a trailing 1 s rolling std of `sensor_combined` accelerometer magnitude, compared against the same thresholds. The two are not the same quantity, so treat the fallback as indicative. Each sample is taken to cover one sample period, so a single 1 Hz sample above the limit counts as 1 s.
4. **GPS gaps** are measured between consecutive samples of `vehicle_gps_position` (fallback `sensor_gps`). Fix type and satellite count are evaluated per sample.
5. **Failsafes and errors** treats `vehicle_status.failsafe != 0` as a failsafe. Log messages are filtered to armed windows when arming is logged. If `vehicle_status` is missing the check still runs on messages and says failsafe state was not logged; it is `unavailable` only when both are absent.
6. A check that raises is reported as `unavailable` instead of failing the request.

## Threshold sources

See `backend/postflight/thresholds.py`; each value carries a comment with its source.

- Battery, GPS and event-merging values come straight from the spec.
- **Vibration (15 / 30 m/s²) is unverified.** It is recalled from PX4's vibration guidance / Flight Review colouring, not checked against the docs page. **Open question for the owner:** confirm or replace these from the PX4 vibration-analysis docs, then tune on real logs.

## Robustness (step 8)

No real Flight Review logs were available when this was built (`logs/` was empty), so step 8 was exercised with the two fixtures plus fuzzing: truncated at 0.1 %-99.9 % and with 200 random bytes flipped, through the full API. Result: only 200 or 400, never a 500, each in under 0.1 s. A corrupted file that pyulog can still partly read returns 200 with whatever survived and **no warning to the user** (pyulog only prints to stdout); surfacing `ULog.file_corrupt` is on the roadmap.

**Still to do by hand:** run 2-3 real logs (one clean, one with warnings), compare flags with the plots, and tune `thresholds.py`. The thresholds have only been exercised on synthetic data and the two short fixtures.

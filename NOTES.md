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
10. **Upload errors:** non-ULog -> 400; over 200 MB -> 413.
11. **Python:** `requires-python >=3.11`; developed locally on 3.12, CI runs 3.11.

## Threshold sources

See `backend/postflight/thresholds.py`; each value carries a comment with its source.

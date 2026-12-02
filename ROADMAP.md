# Roadmap

Each item should link to a GitHub issue with a priority label (`P1` / `P2` / `P3`). Issues are not
opened yet: replace each `#TBD` with the issue number once created. Priorities are a first
suggestion to be changed by the owner.

## Now (v0.2.x)

- [ ] Tune health-check thresholds on 2-3 real Flight Review logs, and confirm the vibration limits against the PX4 vibration-analysis docs (`P1`, #TBD)
- [ ] Warn in the UI when a log is corrupt or truncated but still partly parsed (pyulog's `ULog.file_corrupt`) (`P2`, #TBD)

## Next

1. [ ] **Compare two flights side by side**: overlay plots, diff of check results (`P2`, #TBD)
2. [ ] **Attitude tracking error check**: target vs actual, per axis (`P2`, #TBD)
3. [ ] **CSV and HTML report export** (`P3`, #TBD)

## Later

4. [ ] **Electron installers** for macOS and Windows (`P3`, #TBD)
5. [ ] **ROS 2 bag export** via pyulog's `ulog2ros2bag` (`P3`, #TBD)
6. [ ] **ArduPilot DataFlash log support** (`P3`, #TBD)

## Known limitations

- Upload shows an indeterminate "analysing" bar, not byte-level progress (uses `fetch`, not XHR).
- Uploads are capped at 50 MB (public-demo setting in `MAX_UPLOAD_BYTES`, the Caddyfile and the nginx example); raise all three together.
- No rate limiting on the public demo; each upload is parsed in memory.
- Only multi-instance 0 of each topic is read.
- Vibration fallback (`sensor_combined`) is not the same quantity as `vehicle_imu_status` and shares its thresholds.
- Y-axes don't rescale to the zoomed window; only the x-range is shared.

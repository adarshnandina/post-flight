from pathlib import Path

import numpy as np
import pytest

from postflight.parser import (
    MAX_POINTS,
    InvalidLogError,
    build_series,
    downsample_indices,
    normalise_degrees,
    parse_log,
    quat_to_rpy_deg,
)


def test_summary_fields_filled(old_log_path: Path) -> None:
    log = parse_log(old_log_path.read_bytes(), "sample.ulg")
    s = log.summary
    assert s.filename == "sample.ulg"
    assert s.vehicle_name.startswith("PX4")
    assert s.hardware == "AUAV_X21"
    assert s.firmware_version != "unknown"
    assert 60 < s.duration_s < 80
    assert s.topic_count > 5
    assert s.start_time_utc is None  # no GPS in this log


def test_sitl_summary_has_release_and_utc(sitl_log_path: Path) -> None:
    s = parse_log(sitl_log_path.read_bytes(), "x.ulg").summary
    assert s.firmware_version.startswith("v1.13.0")
    assert s.start_time_utc is not None and s.start_time_utc.startswith("2022-04-29")


def test_messages_in_seconds_since_start(old_log_path: Path) -> None:
    log = parse_log(old_log_path.read_bytes(), "sample.ulg")
    assert len(log.messages) == 4
    assert all(m.level == "ERROR" for m in log.messages)
    assert all(0 < m.t_s < log.summary.duration_s for m in log.messages)


def test_timestamps_start_near_zero_and_increase(old_log_path: Path) -> None:
    log = parse_log(old_log_path.read_bytes(), "sample.ulg")
    att = build_series(log).attitude
    assert att.available
    assert abs(att.t_s[0]) < 1.0
    assert np.all(np.diff(att.t_s) >= 0)
    assert att.t_s[-1] <= log.summary.duration_s + 0.1


def test_series_lengths_match(old_log_path: Path, sitl_log_path: Path) -> None:
    for path in (old_log_path, sitl_log_path):
        s = build_series(parse_log(path.read_bytes(), path.name))
        a = s.attitude
        n = len(a.t_s)
        assert n > 0
        assert all(len(x) == n for x in (a.roll, a.pitch, a.yaw, a.roll_sp, a.pitch_sp, a.yaw_sp))
        assert len(s.altitude.t_s) == len(s.altitude.alt_m) > 0


def test_series_at_most_max_points(old_log_path: Path) -> None:
    log = parse_log(old_log_path.read_bytes(), "sample.ulg")
    full = log.topic("vehicle_attitude")
    assert full is not None and len(full.t_s) > MAX_POINTS  # full resolution is kept
    assert len(build_series(log).attitude.t_s) <= MAX_POINTS


def test_missing_topics_are_unavailable_not_errors(old_log_path: Path) -> None:
    s = build_series(parse_log(old_log_path.read_bytes(), "sample.ulg"))
    assert s.battery.available is False and s.battery.t_s == [] and s.battery.voltage_v == []
    assert s.gps.available is False and s.gps.lat == []


def test_sitl_gps_normalised_to_degrees(sitl_log_path: Path) -> None:
    gps = build_series(parse_log(sitl_log_path.read_bytes(), "x.ulg")).gps
    assert gps.available
    assert all(47.0 < v < 48.0 for v in gps.lat if v is not None)
    assert all(8.0 < v < 9.0 for v in gps.lon if v is not None)


def test_sitl_battery_available(sitl_log_path: Path) -> None:
    bat = build_series(parse_log(sitl_log_path.read_bytes(), "x.ulg")).battery
    assert bat.available and bat.voltage_v[0] == pytest.approx(16.2)


def test_not_ulog_raises() -> None:
    with pytest.raises(InvalidLogError):
        parse_log(b"definitely not a flight log", "bad.ulg")


def test_truncated_header_raises() -> None:
    with pytest.raises(InvalidLogError):
        parse_log(b"ULog\x01\x12\x35\x01", "bad.ulg")


def test_quaternion_to_rpy() -> None:
    half = np.sqrt(0.5)
    q = np.array([[1, 0, 0, 0], [half, half, 0, 0], [half, 0, 0, half], [0, 0, 0, 0]], dtype=float)
    roll, pitch, yaw = quat_to_rpy_deg(q)
    assert (roll[0], pitch[0], yaw[0]) == pytest.approx((0, 0, 0))
    assert roll[1] == pytest.approx(90)  # 90 deg about x
    assert yaw[2] == pytest.approx(90)  # 90 deg about z
    assert np.isnan(roll[3])  # zero quaternion -> NaN, not a crash


def test_normalise_degrees() -> None:
    assert normalise_degrees(np.array([473977417])) == pytest.approx([47.3977417])
    assert normalise_degrees(np.array([47.39, -122.3])) == pytest.approx([47.39, -122.3])


def test_downsample_keeps_spike() -> None:
    x = np.zeros(100_000)
    x[54_321] = 99.0
    idx = downsample_indices([x])
    assert len(idx) <= MAX_POINTS
    assert 54_321 in idx
    assert np.all(np.diff(idx) > 0)


def test_downsample_small_input_unchanged() -> None:
    assert list(downsample_indices([np.arange(10.0)])) == list(range(10))


def test_downsample_many_columns_bounded() -> None:
    rng = np.random.default_rng(0)
    cols = [rng.normal(size=50_000) for _ in range(6)]
    assert len(downsample_indices(cols)) <= MAX_POINTS

"""Health-check tests on small synthetic inputs, so each threshold is hit exactly."""

import numpy as np
import pytest

from postflight.checks import (
    RawEvent,
    check_battery_sag,
    check_failsafes_and_errors,
    check_gps_quality,
    check_vibration,
    merge_events,
    run_checks,
)
from postflight.models import LogMessage, Summary
from postflight.parser import ParsedLog, Topic


def make_log(topics: dict[str, tuple[np.ndarray, dict[str, np.ndarray]]] | None = None,
             messages: list[LogMessage] | None = None) -> ParsedLog:
    summary = Summary(filename="synthetic.ulg", vehicle_name="PX4", firmware_version="x",
                      hardware="x", start_time_utc=None, duration_s=60.0, topic_count=0)
    return ParsedLog(
        summary=summary,
        messages=messages or [],
        topics={k: Topic(np.asarray(t, dtype=float), v) for k, (t, v) in (topics or {}).items()},
    )


def armed_status(t: list[float], states: list[int], failsafe: list[int] | None = None):
    fields = {"arming_state": np.array(states, dtype=np.uint8)}
    if failsafe is not None:
        fields["failsafe"] = np.array(failsafe, dtype=np.int8)
    return (np.array(t), fields)


def battery(v: np.ndarray, t: np.ndarray, cells: int | None = 4):
    fields = {"voltage_v": v.astype(np.float32)}
    if cells is not None:
        fields["cell_count"] = np.full(len(t), cells, dtype=np.uint8)
    return (t, fields)


T = np.arange(0.0, 60.0, 0.5)


# ------------------------------------------------------------------ merging


def test_merge_events_joins_close_events_and_keeps_worst_severity() -> None:
    evs = [RawEvent(10, 11, 1, "a"), RawEvent(12.5, 13, 2, "b"), RawEvent(20, 21, 1, "c")]
    merged = merge_events(evs)
    assert [(e.t_start, e.t_end, e.severity, e.message) for e in merged] == [
        (10, 13, 2, "b"), (20, 21, 1, "c"),
    ]


def test_merge_events_boundary_is_two_seconds() -> None:
    assert len(merge_events([RawEvent(0, 1, 1, "a"), RawEvent(2.9, 3, 1, "b")])) == 1  # 1.9 s gap
    assert len(merge_events([RawEvent(0, 1, 1, "a"), RawEvent(3.0, 4, 1, "b")])) == 2  # 2.0 s gap


# ------------------------------------------------------------------ battery


def test_battery_clean_is_ok() -> None:
    log = make_log({"battery_status": battery(np.full(len(T), 16.0), T)})
    c = check_battery_sag(log)
    assert c.status == "ok" and c.events == []
    assert "4.00 V/cell" in c.summary


def test_battery_sag_warns_with_event_times() -> None:
    v = np.full(len(T), 16.0)
    v[(T >= 30) & (T < 32)] = 14.0  # 12.5 % below the 5 s median, 3.5 V/cell (not below 3.5)
    c = check_battery_sag(make_log({"battery_status": battery(v, T)}))
    assert c.status == "warn"
    assert [(e.t_start_s, e.t_end_s) for e in c.events] == [(30.0, 31.5)]
    assert "sagged 1 time" in c.summary


def test_battery_sag_threshold_is_exactly_eight_percent() -> None:
    v = np.full(len(T), 16.0)
    v[(T >= 30) & (T < 31)] = 16.0 * 0.93  # only 7 % down
    assert check_battery_sag(make_log({"battery_status": battery(v, T)})).status == "ok"


def test_battery_low_cell_voltage_fails() -> None:
    v = np.full(len(T), 16.0)
    v[(T >= 40) & (T < 42)] = 13.0  # 3.25 V/cell, below the 3.3 fail limit
    c = check_battery_sag(make_log({"battery_status": battery(v, T)}))
    assert c.status == "fail"
    assert c.events[0].t_start_s == 40.0
    assert "3.25 V/cell at 40 s" in c.summary


def test_battery_slow_drain_below_warn_cell_voltage_warns() -> None:
    c = check_battery_sag(make_log({"battery_status": battery(np.full(len(T), 13.8), T)}))
    assert c.status == "warn"  # 3.45 V/cell, no sag against its own median
    assert len(c.events) == 1 and c.events[0].t_start_s == 0.0


def test_battery_without_cell_count_skips_cell_rule() -> None:
    c = check_battery_sag(make_log({"battery_status": battery(np.full(len(T), 10.0), T, cells=None)}))
    assert c.status == "ok" and "V at" in c.summary


def test_battery_unavailable_cases() -> None:
    assert check_battery_sag(make_log()).status == "unavailable"
    zero = make_log({"battery_status": battery(np.zeros(len(T)), T)})
    assert check_battery_sag(zero).status == "unavailable"


def test_battery_only_evaluated_while_armed() -> None:
    v = np.full(len(T), 16.0)
    v[(T >= 5) & (T < 6)] = 13.0  # disarmed, must be ignored
    status = armed_status([0, 20, 50], [1, 2, 1])
    ok = check_battery_sag(make_log({"battery_status": battery(v, T), "vehicle_status": status}))
    assert ok.status == "ok" and "never armed" not in ok.summary

    v[(T >= 30) & (T < 31)] = 13.0  # armed
    bad = check_battery_sag(make_log({"battery_status": battery(v, T), "vehicle_status": status}))
    assert bad.status == "fail" and bad.events[0].t_start_s == 30.0


def test_whole_log_fallback_is_stated_in_summary() -> None:
    c = check_battery_sag(make_log({"battery_status": battery(np.full(len(T), 16.0), T)}))
    assert "arming state not logged" in c.summary
    never = armed_status([0, 30], [1, 1])
    c = check_battery_sag(make_log({"battery_status": battery(np.full(len(T), 16.0), T),
                                    "vehicle_status": never}))
    assert "never armed" in c.summary


# ------------------------------------------------------------------ vibration

T1 = np.arange(0.0, 60.0, 1.0)


def imu(x: np.ndarray):
    return (T1, {"accel_vibration_metric": x.astype(np.float32)})


def test_vibration_clean_is_ok() -> None:
    c = check_vibration(make_log({"vehicle_imu_status": imu(np.full(len(T1), 5.0))}))
    assert c.status == "ok" and c.events == []


def test_vibration_warn_and_fail_levels() -> None:
    x = np.full(len(T1), 5.0)
    x[10:15] = 20.0
    warn = check_vibration(make_log({"vehicle_imu_status": imu(x)}))
    assert warn.status == "warn"
    assert [(e.t_start_s, e.t_end_s) for e in warn.events] == [(10.0, 14.0)]
    x[10:15] = 40.0
    fail = check_vibration(make_log({"vehicle_imu_status": imu(x)}))
    assert fail.status == "fail" and fail.events[0].t_start_s == 10.0


def test_vibration_exactly_at_threshold_does_not_flag() -> None:
    c = check_vibration(make_log({"vehicle_imu_status": imu(np.full(len(T1), 15.0))}))
    assert c.status == "ok"


def test_vibration_short_burst_ignored() -> None:
    t = np.arange(0.0, 20.0, 0.1)  # 10 Hz
    x = np.full(len(t), 5.0)
    x[(t >= 5) & (t < 5.5)] = 40.0  # 0.5 s only
    short = check_vibration(make_log({"vehicle_imu_status": (t, {"accel_vibration_metric": x})}))
    assert short.status == "ok"
    x[(t >= 5) & (t < 6.5)] = 40.0  # 1.5 s
    long = check_vibration(make_log({"vehicle_imu_status": (t, {"accel_vibration_metric": x})}))
    assert long.status == "fail"


def _sensor_combined(swing: float):
    """100 Hz accel z that alternates 9.81 -> 9.81 + swing sample to sample during 10-15 s.

    Magnitude std during the burst is about swing / 2.
    """
    t = np.arange(0.0, 30.0, 0.01)
    z = np.full(len(t), 9.81)
    burst = (t >= 10) & (t < 15) & (np.arange(len(t)) % 2 == 0)
    z[burst] += swing
    fields = {f"accelerometer_m_s2[{i}]": np.zeros(len(t)) for i in range(3)}
    fields["accelerometer_m_s2[2]"] = z
    return (t, fields)


def test_vibration_fallback_to_sensor_combined() -> None:
    clean = check_vibration(make_log({"sensor_combined": _sensor_combined(0.0)}))
    assert clean.status == "ok" and "rolling std" in clean.summary
    bad = check_vibration(make_log({"sensor_combined": _sensor_combined(80.0)}))
    assert bad.status == "fail"
    assert 10.0 <= bad.events[0].t_start_s <= 11.5


def test_vibration_unavailable() -> None:
    assert check_vibration(make_log()).status == "unavailable"


# ------------------------------------------------------------------ GPS


def gps_topic(t: np.ndarray, fix: int = 3, sats: int = 10):
    return (t, {"lat": np.full(len(t), 47.0), "lon": np.full(len(t), 8.0),
                "fix_type": np.full(len(t), fix, dtype=np.uint8),
                "satellites_used": np.full(len(t), sats, dtype=np.uint8)})


TG = np.round(np.arange(0.0, 30.0, 0.2), 3)


def test_gps_clean_is_ok() -> None:
    c = check_gps_quality(make_log({"vehicle_gps_position": gps_topic(TG)}))
    assert c.status == "ok" and c.events == []


def test_gps_small_gap_warns_with_exact_times() -> None:
    t = TG[(TG < 10.2) | (TG > 11.4)]  # samples at 10.0 then 11.6
    c = check_gps_quality(make_log({"vehicle_gps_position": gps_topic(t)}))
    assert c.status == "warn"
    assert [(e.t_start_s, e.t_end_s) for e in c.events] == [(10.0, 11.6)]


def test_gps_long_gap_fails() -> None:
    t = TG[(TG < 10.2) | (TG > 16.0)]  # 10.0 -> 16.2 = 6.2 s
    c = check_gps_quality(make_log({"vehicle_gps_position": gps_topic(t)}))
    assert c.status == "fail" and "longest 6.2 s" in c.summary


def test_gps_gap_of_exactly_one_second_is_ok() -> None:
    t = np.array([0.0, 1.0, 2.0, 3.0])
    assert check_gps_quality(make_log({"vehicle_gps_position": gps_topic(t)})).status == "ok"


def test_gps_fix_type_and_satellites() -> None:
    assert check_gps_quality(make_log({"vehicle_gps_position": gps_topic(TG, fix=2)})).status == "warn"
    assert check_gps_quality(make_log({"vehicle_gps_position": gps_topic(TG, sats=5)})).status == "warn"
    assert check_gps_quality(make_log({"vehicle_gps_position": gps_topic(TG, sats=6)})).status == "ok"


def test_gps_uses_sensor_gps_fallback_and_unavailable() -> None:
    assert check_gps_quality(make_log({"sensor_gps": gps_topic(TG)})).status == "ok"
    assert check_gps_quality(make_log()).status == "unavailable"


# ------------------------------------------------------------------ failsafes and errors


def msg(t: float, level: str, text: str = "something") -> LogMessage:
    return LogMessage(t_s=t, level=level, text=text)


def test_failsafes_clean_is_ok() -> None:
    log = make_log({"vehicle_status": armed_status([0, 10, 20], [2, 2, 2], [0, 0, 0])},
                   [msg(5, "INFO")])
    c = check_failsafes_and_errors(log)
    assert c.status == "ok" and c.events == []


def test_warning_message_warns_and_error_fails() -> None:
    warn = check_failsafes_and_errors(make_log(messages=[msg(12.0, "WARNING", "low battery")]))
    assert warn.status == "warn"
    assert (warn.events[0].t_start_s, warn.events[0].t_end_s) == (12.0, 12.0)
    assert "low battery" in warn.events[0].message
    err = check_failsafes_and_errors(make_log(messages=[msg(12.0, "WARNING"), msg(30.0, "ERROR")]))
    assert err.status == "fail" and len(err.events) == 2
    crit = check_failsafes_and_errors(make_log(messages=[msg(1.0, "CRITICAL")]))
    assert crit.status == "fail"


def test_failsafe_flag_fails_with_event_times() -> None:
    t = [0.0, 10.0, 20.0, 30.0, 40.0]
    status = armed_status(t, [2] * 5, [0, 0, 1, 1, 0])
    c = check_failsafes_and_errors(make_log({"vehicle_status": status}))
    assert c.status == "fail"
    assert (c.events[0].t_start_s, c.events[0].t_end_s) == (20.0, 40.0)


def test_close_messages_merge_into_one_event() -> None:
    c = check_failsafes_and_errors(make_log(messages=[msg(10.0, "WARNING"), msg(11.0, "WARNING")]))
    assert len(c.events) == 1
    assert (c.events[0].t_start_s, c.events[0].t_end_s) == (10.0, 11.0)


def test_messages_ignored_while_disarmed_when_arming_is_logged() -> None:
    status = armed_status([0, 20, 50], [1, 2, 1], [0, 0, 0])
    log = make_log({"vehicle_status": status}, [msg(5.0, "ERROR"), msg(30.0, "WARNING")])
    c = check_failsafes_and_errors(log)
    assert c.status == "warn" and [e.t_start_s for e in c.events] == [30.0]


def test_failsafes_without_status_topic_still_checks_messages() -> None:
    c = check_failsafes_and_errors(make_log(messages=[msg(1.0, "ERROR")]))
    assert c.status == "fail" and "not logged" in c.summary


def test_failsafes_unavailable_without_status_or_messages() -> None:
    assert check_failsafes_and_errors(make_log()).status == "unavailable"


# ------------------------------------------------------------------ all together


def test_run_checks_returns_four_checks_and_never_raises() -> None:
    results = run_checks(make_log())
    assert [c.id for c in results] == ["battery_sag", "vibration", "gps_quality", "failsafes_errors"]
    assert all(c.status == "unavailable" for c in results)


@pytest.mark.parametrize("bad", [np.array([np.nan, 16.0, 16.0]), np.array([16.0, np.inf, 16.0])])
def test_battery_survives_non_finite_values(bad: np.ndarray) -> None:
    t = np.array([0.0, 1.0, 2.0])
    c = check_battery_sag(make_log({"battery_status": battery(bad, t)}))
    assert c.status in {"ok", "warn", "fail", "unavailable"}

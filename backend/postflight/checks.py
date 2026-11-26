"""Rule-based health checks. Each is a pure function `(ParsedLog) -> HealthCheck`.

Checks run on full-resolution data. Thresholds live in `thresholds.py`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from postflight import thresholds as th
from postflight.models import Event, HealthCheck, Status
from postflight.parser import ParsedLog, Topic, gps_topic

WARN, FAIL = 1, 2
_STATUS: dict[int, Status] = {0: "ok", WARN: "warn", FAIL: "fail"}

Window = tuple[float, float]


@dataclass
class RawEvent:
    t_start: float
    t_end: float
    severity: int
    message: str
    kind: str = ""


# ---------------------------------------------------------------- shared helpers


def armed_windows(log: ParsedLog) -> tuple[list[Window] | None, str]:
    """Time windows during which the vehicle was armed.

    Returns (None, note) when the whole log should be used instead: arming state not logged,
    or the vehicle never armed in this log. `note` says which, for the check summary.
    """
    status = log.topic("vehicle_status")
    if status is None or not status.has("arming_state"):
        return None, "arming state not logged, so the whole log was checked"
    armed = status.fields["arming_state"] == th.ARMED_STATE
    if not armed.any():
        return None, "vehicle never armed in this log, so the whole log was checked"
    t = status.t_s
    windows: list[Window] = []
    start: float | None = None
    for i in range(len(t)):
        if armed[i] and start is None:
            start = float(t[i])
        elif not armed[i] and start is not None:
            windows.append((start, float(t[i])))
            start = None
    if start is not None:
        windows.append((start, float("inf")))
    return windows, ""


def in_windows(t: np.ndarray, windows: list[Window] | None) -> np.ndarray:
    if windows is None:
        return np.ones(len(t), dtype=bool)
    mask = np.zeros(len(t), dtype=bool)
    for lo, hi in windows:
        mask |= (t >= lo) & (t <= hi)
    return mask


def runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Inclusive (first, last) index pairs of consecutive True values."""
    if not mask.any():
        return []
    padded = np.concatenate(([False], mask, [False]))
    d = np.diff(padded.astype(np.int8))
    starts = np.flatnonzero(d == 1)
    ends = np.flatnonzero(d == -1) - 1
    return list(zip(starts.tolist(), ends.tolist(), strict=True))


def merge_events(events: list[RawEvent], gap: float = th.EVENT_MERGE_GAP_S) -> list[RawEvent]:
    """Merge events closer than `gap` seconds. The merged event keeps the worst severity."""
    merged: list[RawEvent] = []
    for ev in sorted(events, key=lambda e: e.t_start):
        if merged and ev.t_start - merged[-1].t_end < gap:
            cur = merged[-1]
            if ev.severity > cur.severity:
                cur.severity, cur.message = ev.severity, ev.message
            cur.t_end = max(cur.t_end, ev.t_end)
            cur.kind = cur.kind if ev.kind in cur.kind.split("+") else f"{cur.kind}+{ev.kind}"
        else:
            merged.append(RawEvent(ev.t_start, ev.t_end, ev.severity, ev.message, ev.kind))
    return merged


def _finish(id_: str, name: str, events: list[RawEvent], summary: str, note: str) -> HealthCheck:
    severity = max((e.severity for e in events), default=0)
    if note:
        summary = f"{summary.rstrip('.')}; {note}."
    return HealthCheck(
        id=id_,
        name=name,
        status=_STATUS[severity],
        summary=summary,
        events=[
            Event(t_start_s=round(e.t_start, 3), t_end_s=round(e.t_end, 3), message=e.message)
            for e in events
        ],
    )


def _unavailable(id_: str, name: str, why: str) -> HealthCheck:
    return HealthCheck(id=id_, name=name, status="unavailable", summary=why, events=[])


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _median_dt(t: np.ndarray) -> float:
    return float(np.median(np.diff(t))) if len(t) > 1 else 0.0


# ---------------------------------------------------------------- 1. battery sag


def _trailing_median(t: np.ndarray, v: np.ndarray, window: float) -> np.ndarray:
    out = np.empty_like(v)
    lo = np.searchsorted(t, t - window, side="left")
    for i in range(len(t)):
        out[i] = np.median(v[lo[i] : i + 1])
    return out


def check_battery_sag(log: ParsedLog) -> HealthCheck:
    id_, name = "battery_sag", "Battery sag"
    bat = log.topic("battery_status")
    if bat is None or not bat.has("voltage_v"):
        return _unavailable(id_, name, "No battery data in this log.")
    volts = bat.fields["voltage_v"]
    valid = np.isfinite(volts) & (volts > th.BATTERY_MIN_VALID_V)
    if not valid.any():
        return _unavailable(id_, name, "Battery voltage was not measured in this log.")
    windows, note = armed_windows(log)
    keep = valid & in_windows(bat.t_s, windows)
    if not keep.any():
        return _finish(id_, name, [], "No battery samples while armed.", note)

    t = bat.t_s[keep]
    v = bat.fields["voltage_v"][keep].astype(np.float64)
    cells = None
    if bat.has("cell_count"):
        c = bat.fields["cell_count"][keep].astype(np.float64)
        if (c > 0).all():
            cells = c
    per_cell = v / cells if cells is not None else None

    median = _trailing_median(t, v, th.BATTERY_SAG_WINDOW_S)
    sag = v <= median * (1.0 - th.BATTERY_SAG_FRACTION)
    events: list[RawEvent] = []
    for a, b in runs(sag):
        events.append(RawEvent(
            float(t[a]), float(t[b]), WARN,
            f"Voltage {100 * (1 - v[a:b + 1].min() / median[a:b + 1][np.argmin(v[a:b + 1])]):.0f}% "
            f"below its {th.BATTERY_SAG_WINDOW_S:g} s median (low {v[a:b + 1].min():.2f} V)",
            "sag",
        ))
    if per_cell is not None:
        for mask, sev, limit in (
            (per_cell < th.CELL_VOLTAGE_FAIL_V, FAIL, th.CELL_VOLTAGE_FAIL_V),
            ((per_cell < th.CELL_VOLTAGE_WARN_V) & ~(per_cell < th.CELL_VOLTAGE_FAIL_V), WARN,
             th.CELL_VOLTAGE_WARN_V),
        ):
            for a, b in runs(mask):
                events.append(RawEvent(
                    float(t[a]), float(t[b]), sev,
                    f"Cell voltage below {limit:g} V (low {per_cell[a:b + 1].min():.2f} V/cell)",
                    "cell",
                ))
    merged = merge_events(events)

    if per_cell is not None:
        i = int(np.argmin(per_cell))
        lowest = f"{per_cell[i]:.2f} V/cell at {t[i]:.0f} s"
    else:
        i = int(np.argmin(v))
        lowest = f"{v[i]:.2f} V at {t[i]:.0f} s"
    n_sag = sum("sag" in e.kind for e in merged)
    n_cell = sum("cell" in e.kind for e in merged)
    if not merged:
        summary = f"No battery sag; lowest {lowest}."
    else:
        parts = []
        if n_sag:
            parts.append(f"Voltage sagged {_plural(n_sag, 'time')}")
        if n_cell:
            parts.append(f"cell voltage was low in {_plural(n_cell, 'event')}")
        summary = "; ".join(parts) + f"; lowest {lowest}."
        summary = summary[0].upper() + summary[1:]
    return _finish(id_, name, merged, summary, note)


# ---------------------------------------------------------------- 2. vibration


def _rolling_std(t: np.ndarray, x: np.ndarray, window: float) -> np.ndarray:
    """Trailing-window standard deviation via cumulative sums."""
    c1 = np.concatenate(([0.0], np.cumsum(x)))
    c2 = np.concatenate(([0.0], np.cumsum(x * x)))
    lo = np.searchsorted(t, t - window, side="left")
    hi = np.arange(len(t)) + 1
    n = hi - lo
    mean = (c1[hi] - c1[lo]) / n
    var = np.maximum((c2[hi] - c2[lo]) / n - mean * mean, 0.0)
    return np.sqrt(var)


def _vibration_metric(log: ParsedLog) -> tuple[np.ndarray, np.ndarray, str] | None:
    imu = log.topic("vehicle_imu_status")
    if imu is not None and imu.has("accel_vibration_metric"):
        return imu.t_s, imu.fields["accel_vibration_metric"].astype(np.float64), "accel vibration metric"
    sc = log.topic("sensor_combined")
    names = [f"accelerometer_m_s2[{i}]" for i in range(3)]
    if sc is not None and sc.has(*names) and len(sc.t_s) > 2:
        mag = np.linalg.norm(np.column_stack([sc.fields[n] for n in names]).astype(np.float64), axis=1)
        std = _rolling_std(sc.t_s, mag, th.VIBRATION_FALLBACK_WINDOW_S)
        std[sc.t_s < sc.t_s[0] + th.VIBRATION_FALLBACK_WINDOW_S] = 0.0  # window not yet full
        return sc.t_s, std, "rolling std of accelerometer magnitude"
    return None


def check_vibration(log: ParsedLog) -> HealthCheck:
    id_, name = "vibration", "Vibration"
    metric = _vibration_metric(log)
    if metric is None:
        return _unavailable(id_, name, "No vibration or accelerometer data in this log.")
    t_all, x_all, source = metric
    windows, note = armed_windows(log)
    keep = in_windows(t_all, windows)
    t, x = t_all[keep], x_all[keep]
    if len(t) == 0:
        return _finish(id_, name, [], "No vibration samples while armed.", note)

    dt = _median_dt(t_all)
    events: list[RawEvent] = []
    for mask, sev, limit in (
        (x > th.VIBRATION_FAIL_M_S2, FAIL, th.VIBRATION_FAIL_M_S2),
        ((x > th.VIBRATION_WARN_M_S2) & ~(x > th.VIBRATION_FAIL_M_S2), WARN, th.VIBRATION_WARN_M_S2),
    ):
        for a, b in runs(mask):
            if t[b] - t[a] + dt >= th.VIBRATION_MIN_DURATION_S:  # a sample covers one period
                events.append(RawEvent(
                    float(t[a]), float(t[b]), sev,
                    f"Vibration above {limit:g} m/s² (peak {x[a:b + 1].max():.1f})", "vibe",
                ))
    merged = merge_events(events)
    i = int(np.argmax(x))
    peak = f"peak {x[i]:.3g} m/s² at {t[i]:.0f} s"
    if merged:
        summary = f"Vibration was high {_plural(len(merged), 'time')}; {peak} ({source})."
    else:
        summary = f"Vibration stayed within limits; {peak} ({source})."
    return _finish(id_, name, merged, summary, note)


# ---------------------------------------------------------------- 3. GPS quality


def check_gps_quality(log: ParsedLog) -> HealthCheck:
    id_, name = "gps_quality", "GPS quality"
    gps: Topic | None = gps_topic(log)
    if gps is None:
        return _unavailable(id_, name, "No GPS data in this log.")
    windows, note = armed_windows(log)
    t = gps.t_s
    events: list[RawEvent] = []

    gaps = np.diff(t)
    gap_in_window = in_windows(t[:-1], windows)
    longest = 0.0
    for i in np.flatnonzero((gaps > th.GPS_GAP_WARN_S) & gap_in_window):
        g = float(gaps[i])
        longest = max(longest, g)
        sev = FAIL if g > th.GPS_GAP_FAIL_S else WARN
        events.append(RawEvent(float(t[i]), float(t[i + 1]), sev, f"No GPS data for {g:.1f} s", "gap"))

    keep = in_windows(t, windows)
    bad_fix = np.zeros(len(t), dtype=bool)
    if gps.has("fix_type"):
        bad_fix = gps.fields["fix_type"] < th.GPS_MIN_FIX_TYPE
    bad_sats = np.zeros(len(t), dtype=bool)
    if gps.has("satellites_used"):
        bad_sats = gps.fields["satellites_used"] < th.GPS_MIN_SATELLITES
    for mask, kind, msg in (
        (bad_fix & keep, "fix", f"No 3D GPS fix (fix type below {th.GPS_MIN_FIX_TYPE})"),
        (bad_sats & keep, "sats", f"Fewer than {th.GPS_MIN_SATELLITES} satellites"),
    ):
        for a, b in runs(mask):
            events.append(RawEvent(float(t[a]), float(t[b]), WARN, msg, kind))
    merged = merge_events(events)

    if not merged:
        summary = "GPS had a 3D fix, enough satellites and no data gaps."
    else:
        bits = []
        n_gap = sum("gap" in e.kind for e in merged)
        if n_gap:
            bits.append(f"{_plural(n_gap, 'data gap')} (longest {longest:.1f} s)")
        if any("fix" in e.kind for e in merged):
            bits.append("periods without a 3D fix")
        if any("sats" in e.kind for e in merged):
            bits.append(f"periods with fewer than {th.GPS_MIN_SATELLITES} satellites")
        summary = "GPS had " + ", ".join(bits) + "."
    return _finish(id_, name, merged, summary, note)


# ---------------------------------------------------------------- 4. failsafes and log errors


def check_failsafes_and_errors(log: ParsedLog) -> HealthCheck:
    id_, name = "failsafes_errors", "Failsafes and log errors"
    status = log.topic("vehicle_status")
    has_failsafe = status is not None and status.has("failsafe")
    if not has_failsafe and not log.messages:
        return _unavailable(id_, name, "No vehicle status or log messages in this log.")
    windows, note = armed_windows(log)
    events: list[RawEvent] = []

    if has_failsafe and status is not None:
        t = status.t_s
        flag = (status.fields["failsafe"] != 0) & in_windows(t, windows)
        dt = _median_dt(t)
        for a, b in runs(flag):
            events.append(RawEvent(
                float(t[a]), float(t[b]) + dt, FAIL, "Failsafe active", "failsafe",
            ))

    n_warn = n_err = 0
    for m in log.messages:
        level = m.level.upper()
        if level in th.ERROR_LEVELS:
            sev = FAIL
        elif level in th.WARNING_LEVELS:
            sev = WARN
        else:
            continue
        if windows is not None and not any(lo <= m.t_s <= hi for lo, hi in windows):
            continue
        n_err += sev == FAIL
        n_warn += sev == WARN
        events.append(RawEvent(m.t_s, m.t_s, sev, f"{level}: {m.text}", "msg"))
    merged = merge_events(events)

    n_fs = sum("failsafe" in e.kind for e in merged)
    if not merged:
        summary = "No failsafes, warnings or errors."
    else:
        bits = []
        if n_fs:
            bits.append(_plural(n_fs, "failsafe event"))
        if n_err:
            bits.append(_plural(n_err, "error message"))
        if n_warn:
            bits.append(_plural(n_warn, "warning message"))
        summary = "Found " + ", ".join(bits) + "."
    if not has_failsafe:
        summary += " Failsafe state was not logged."
    return _finish(id_, name, merged, summary, note)


# ---------------------------------------------------------------- entry point

ALL_CHECKS: list[Callable[[ParsedLog], HealthCheck]] = [
    check_battery_sag,
    check_vibration,
    check_gps_quality,
    check_failsafes_and_errors,
]


def run_checks(log: ParsedLog) -> list[HealthCheck]:
    """Run every check. One failing check must not take the others down."""
    results: list[HealthCheck] = []
    for fn in ALL_CHECKS:
        try:
            results.append(fn(log))
        except Exception as exc:  # noqa: BLE001 - report as unavailable instead of a 500
            id_ = fn.__name__.removeprefix("check_")
            results.append(_unavailable(id_, id_.replace("_", " ").capitalize(), f"Check failed: {exc}"))
    return results

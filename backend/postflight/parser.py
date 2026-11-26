"""ULog -> summary, messages and plot series.

Checks run on full-resolution data held in `ParsedLog`; only the series sent to the
browser are downsampled (see `downsample`).
"""

from __future__ import annotations

import io
import itertools
from dataclasses import dataclass, field
from datetime import UTC, datetime

import numpy as np
from pyulog import ULog

from postflight.models import (
    AltitudeSeries,
    AttitudeSeries,
    BatterySeries,
    GpsSeries,
    LogMessage,
    SeriesGroup,
    Summary,
)

MAX_POINTS = 2000
ULOG_MAGIC = b"ULog\x01\x12\x35"

# MAV_TYPE values worth naming; anything else is shown as just "PX4".
MAV_TYPES = {1: "fixed wing", 2: "quadrotor", 3: "coaxial", 4: "helicopter", 13: "hexarotor",
             14: "octorotor", 19: "VTOL", 20: "VTOL", 21: "VTOL"}


class InvalidLogError(ValueError):
    """The uploaded bytes are not a readable ULog file."""


@dataclass
class Topic:
    """One topic instance (multi_id 0) with time in seconds since log start."""

    t_s: np.ndarray
    fields: dict[str, np.ndarray]

    def has(self, *names: str) -> bool:
        return all(n in self.fields for n in names)


@dataclass
class ParsedLog:
    summary: Summary
    messages: list[LogMessage] = field(default_factory=list)
    topics: dict[str, Topic] = field(default_factory=dict)

    def topic(self, name: str) -> Topic | None:
        t = self.topics.get(name)
        return t if t is not None and len(t.t_s) > 0 else None


# ---------------------------------------------------------------- helpers


def quat_to_rpy_deg(q: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Quaternions (N,4) as [w, x, y, z] -> roll, pitch, yaw in degrees.

    Rows with zero norm give NaN.
    """
    q = q.astype(np.float64)
    norm = np.linalg.norm(q, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        q = q / norm[:, None]
    w, x, y, z = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    roll = np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    pitch = np.arcsin(np.clip(2 * (w * y - z * x), -1.0, 1.0))
    yaw = np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return np.degrees(roll), np.degrees(pitch), np.degrees(yaw)


def normalise_degrees(a: np.ndarray) -> np.ndarray:
    """GPS lat/lon as degrees; some firmware logs integers scaled by 1e7."""
    a = a.astype(np.float64)
    if a.size and np.nanmax(np.abs(a)) > 360.0:
        a = a / 1e7
    return a


def downsample_indices(columns: list[np.ndarray], max_points: int = MAX_POINTS) -> np.ndarray:
    """Indices of at most `max_points` samples, keeping each bucket's min and max per column."""
    n = len(columns[0])
    if n <= max_points:
        return np.arange(n)
    clean = [np.nan_to_num(c.astype(np.float64), nan=0.0) for c in columns]
    buckets = max(1, max_points // 2)
    while True:
        edges = np.linspace(0, n, buckets + 1).astype(int)
        keep: set[int] = set()
        for lo, hi in itertools.pairwise(edges):
            if hi <= lo:
                continue
            for c in clean:
                seg = c[lo:hi]
                keep.add(lo + int(np.argmin(seg)))
                keep.add(lo + int(np.argmax(seg)))
        if len(keep) <= max_points or buckets == 1:
            return np.array(sorted(keep))[:max_points]
        buckets = max(1, int(buckets * 0.8))


def _clean(a: np.ndarray, digits: int) -> list[float | None]:
    """NaN/inf -> None so the JSON stays valid."""
    out: list[float | None] = []
    for v in np.round(a.astype(np.float64), digits):
        out.append(float(v) if np.isfinite(v) else None)
    return out


def _times(a: np.ndarray) -> list[float]:
    return [float(v) for v in np.round(a, 4)]


def _zero_order_hold(t_src: np.ndarray, v_src: np.ndarray, t_dst: np.ndarray) -> np.ndarray:
    """Value of the latest source sample at each destination time (NaN before the first)."""
    idx = np.searchsorted(t_src, t_dst, side="right") - 1
    out = np.where(idx >= 0, v_src[np.clip(idx, 0, None)], np.nan)
    return out.astype(np.float64)


def _quat(topic: Topic, prefix: str) -> np.ndarray | None:
    names = [f"{prefix}[{i}]" for i in range(4)]
    if not topic.has(*names):
        return None
    return np.column_stack([topic.fields[n] for n in names])


# ---------------------------------------------------------------- summary


def _firmware_version(info: dict) -> str:
    release = info.get("ver_sw_release")
    sha = str(info.get("ver_sw", ""))[:7]
    if isinstance(release, int) and release > 0:
        major, minor, patch = (release >> 24) & 0xFF, (release >> 16) & 0xFF, (release >> 8) & 0xFF
        base = f"v{major}.{minor}.{patch}"
        return f"{base} ({sha})" if sha else base
    return sha or "unknown"


def _start_time_utc(ulog: ULog) -> str | None:
    """UTC wall-clock at log start, from the first GPS sample with a UTC time and a 3D fix."""
    for d in ulog.data_list:
        if d.name not in ("vehicle_gps_position", "sensor_gps") or d.multi_id != 0:
            continue
        if "time_utc_usec" not in d.data or "fix_type" not in d.data:
            continue
        ok = (d.data["time_utc_usec"] > 1_000_000_000_000_000) & (d.data["fix_type"] >= 3)
        if ok.any():
            i = int(np.argmax(ok))
            utc_us = int(d.data["time_utc_usec"][i]) - (
                int(d.data["timestamp"][i]) - ulog.start_timestamp
            )
            return datetime.fromtimestamp(utc_us / 1e6, tz=UTC).isoformat()
    return None


def _vehicle_name(ulog: ULog, topics: dict[str, Topic]) -> str:
    name = str(ulog.msg_info_dict.get("sys_name", "PX4"))
    status = topics.get("vehicle_status")
    if status is not None and "system_type" in status.fields and len(status.t_s):
        kind = MAV_TYPES.get(int(status.fields["system_type"][-1]))
        if kind:
            return f"{name} {kind}"
    return name


# ---------------------------------------------------------------- parse


def parse_log(data: bytes | io.BytesIO, filename: str) -> ParsedLog:
    """Parse ULog bytes. Raises InvalidLogError if they are not a readable ULog."""
    raw = data.getvalue() if isinstance(data, io.BytesIO) else data
    if not raw.startswith(ULOG_MAGIC):
        raise InvalidLogError("Not a valid ULog file (bad header).")
    try:
        ulog = ULog(io.BytesIO(raw))
    except Exception as exc:  # pyulog raises ULogException and, on odd input, others
        raise InvalidLogError(f"Could not parse ULog file: {exc}") from exc

    start = ulog.start_timestamp
    topics: dict[str, Topic] = {}
    all_names: set[str] = set()
    for d in ulog.data_list:
        all_names.add(d.name)
        if d.multi_id != 0 or d.name in topics:  # instance 0 only (see NOTES.md)
            continue
        t = (d.data["timestamp"].astype(np.float64) - start) / 1e6
        topics[d.name] = Topic(t, {k: v for k, v in d.data.items() if k != "timestamp"})

    messages = [
        LogMessage(t_s=round((m.timestamp - start) / 1e6, 3), level=m.log_level_str(), text=m.message)
        for m in ulog.logged_messages
    ]
    summary = Summary(
        filename=filename,
        vehicle_name=_vehicle_name(ulog, topics),
        firmware_version=_firmware_version(ulog.msg_info_dict),
        hardware=str(ulog.msg_info_dict.get("ver_hw", "unknown")),
        start_time_utc=_start_time_utc(ulog),
        duration_s=round((ulog.last_timestamp - start) / 1e6, 3),
        topic_count=len(all_names),
    )
    return ParsedLog(summary=summary, messages=messages, topics=topics)


# ---------------------------------------------------------------- series


def attitude_series(log: ParsedLog) -> AttitudeSeries:
    att = log.topic("vehicle_attitude")
    q = _quat(att, "q") if att else None
    if att is None or q is None:
        return AttitudeSeries(available=False)
    cols = list(quat_to_rpy_deg(q))
    sp_cols = [np.full(len(att.t_s), np.nan)] * 3
    sp = log.topic("vehicle_attitude_setpoint")
    qd = _quat(sp, "q_d") if sp else None
    if sp is not None and qd is not None:
        sp_cols = [_zero_order_hold(sp.t_s, c, att.t_s) for c in quat_to_rpy_deg(qd)]
    has_sp = qd is not None
    idx = downsample_indices(cols + (sp_cols if has_sp else []))
    return AttitudeSeries(
        available=True,
        t_s=_times(att.t_s[idx]),
        roll=_clean(cols[0][idx], 2), pitch=_clean(cols[1][idx], 2), yaw=_clean(cols[2][idx], 2),
        roll_sp=_clean(sp_cols[0][idx], 2) if has_sp else [],
        pitch_sp=_clean(sp_cols[1][idx], 2) if has_sp else [],
        yaw_sp=_clean(sp_cols[2][idx], 2) if has_sp else [],
    )


def altitude_series(log: ParsedLog) -> AltitudeSeries:
    pos = log.topic("vehicle_local_position")
    if pos is not None and pos.has("z"):
        alt = -pos.fields["z"].astype(np.float64)  # NED z is down
    else:
        pos = log.topic("vehicle_global_position")
        if pos is None or not pos.has("alt"):
            return AltitudeSeries(available=False)
        alt = pos.fields["alt"].astype(np.float64)
    idx = downsample_indices([alt])
    return AltitudeSeries(available=True, t_s=_times(pos.t_s[idx]), alt_m=_clean(alt[idx], 3))


def battery_series(log: ParsedLog) -> BatterySeries:
    bat = log.topic("battery_status")
    if bat is None or not bat.has("voltage_v", "current_a"):
        return BatterySeries(available=False)
    v, c = bat.fields["voltage_v"], bat.fields["current_a"]
    idx = downsample_indices([v, c])
    return BatterySeries(
        available=True, t_s=_times(bat.t_s[idx]),
        voltage_v=_clean(v[idx], 3), current_a=_clean(c[idx], 3),
    )


def gps_topic(log: ParsedLog) -> Topic | None:
    for name in ("vehicle_gps_position", "sensor_gps"):
        t = log.topic(name)
        if t is not None and t.has("lat", "lon"):
            return t
    return None


def gps_series(log: ParsedLog) -> GpsSeries:
    gps = gps_topic(log)
    if gps is None:
        return GpsSeries(available=False)
    lat, lon = normalise_degrees(gps.fields["lat"]), normalise_degrees(gps.fields["lon"])
    keep = (lat != 0) | (lon != 0)  # (0, 0) means "no position yet"
    if not keep.any():
        return GpsSeries(available=False)
    t, lat, lon = gps.t_s[keep], lat[keep], lon[keep]
    idx = downsample_indices([lat, lon])
    return GpsSeries(available=True, t_s=_times(t[idx]), lat=_clean(lat[idx], 7), lon=_clean(lon[idx], 7))


def build_series(log: ParsedLog) -> SeriesGroup:
    return SeriesGroup(
        attitude=attitude_series(log),
        altitude=altitude_series(log),
        battery=battery_series(log),
        gps=gps_series(log),
    )

"""Pydantic response models. Mirrored by frontend/src/types.ts."""

from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["ok", "warn", "fail", "unavailable"]


class Summary(BaseModel):
    filename: str
    vehicle_name: str
    firmware_version: str
    hardware: str
    start_time_utc: str | None
    duration_s: float
    topic_count: int


class LogMessage(BaseModel):
    t_s: float
    level: str
    text: str


class AttitudeSeries(BaseModel):
    available: bool
    t_s: list[float] = Field(default_factory=list)
    roll: list[float | None] = Field(default_factory=list)
    pitch: list[float | None] = Field(default_factory=list)
    yaw: list[float | None] = Field(default_factory=list)
    roll_sp: list[float | None] = Field(default_factory=list)
    pitch_sp: list[float | None] = Field(default_factory=list)
    yaw_sp: list[float | None] = Field(default_factory=list)


class AltitudeSeries(BaseModel):
    available: bool
    t_s: list[float] = Field(default_factory=list)
    alt_m: list[float | None] = Field(default_factory=list)


class BatterySeries(BaseModel):
    available: bool
    t_s: list[float] = Field(default_factory=list)
    voltage_v: list[float | None] = Field(default_factory=list)
    current_a: list[float | None] = Field(default_factory=list)


class GpsSeries(BaseModel):
    available: bool
    t_s: list[float] = Field(default_factory=list)
    lat: list[float | None] = Field(default_factory=list)
    lon: list[float | None] = Field(default_factory=list)


class SeriesGroup(BaseModel):
    attitude: AttitudeSeries
    altitude: AltitudeSeries
    battery: BatterySeries
    gps: GpsSeries


class Event(BaseModel):
    t_start_s: float
    t_end_s: float
    message: str


class HealthCheck(BaseModel):
    id: str
    name: str
    status: Status
    summary: str
    events: list[Event] = Field(default_factory=list)


class AnalysisResult(BaseModel):
    summary: Summary
    messages: list[LogMessage]
    series: SeriesGroup
    checks: list[HealthCheck]

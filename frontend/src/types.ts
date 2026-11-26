// Mirrors backend/postflight/models.py. Keep the two in sync.

export type CheckStatus = "ok" | "warn" | "fail" | "unavailable";

export interface Summary {
  filename: string;
  vehicle_name: string;
  firmware_version: string;
  hardware: string;
  start_time_utc: string | null;
  duration_s: number;
  topic_count: number;
}

export interface LogMessage {
  t_s: number;
  level: string;
  text: string;
}

export type Num = number | null;

export interface AttitudeSeries {
  available: boolean;
  t_s: number[];
  roll: Num[];
  pitch: Num[];
  yaw: Num[];
  roll_sp: Num[];
  pitch_sp: Num[];
  yaw_sp: Num[];
}

export interface AltitudeSeries {
  available: boolean;
  t_s: number[];
  alt_m: Num[];
}

export interface BatterySeries {
  available: boolean;
  t_s: number[];
  voltage_v: Num[];
  current_a: Num[];
}

export interface GpsSeries {
  available: boolean;
  t_s: number[];
  lat: Num[];
  lon: Num[];
}

export interface SeriesGroup {
  attitude: AttitudeSeries;
  altitude: AltitudeSeries;
  battery: BatterySeries;
  gps: GpsSeries;
}

export interface CheckEvent {
  t_start_s: number;
  t_end_s: number;
  message: string;
}

export interface HealthCheck {
  id: string;
  name: string;
  status: CheckStatus;
  summary: string;
  events: CheckEvent[];
}

export interface AnalysisResult {
  summary: Summary;
  messages: LogMessage[];
  series: SeriesGroup;
  checks: HealthCheck[];
}

import type { CheckStatus, LogMessage } from "./types";

/** 75.4 -> "1:15.4"; 3725 -> "1:02:05.0". */
export function formatTime(seconds: number): string {
  const sign = seconds < 0 ? "-" : "";
  const total = Math.abs(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total - h * 3600 - m * 60;
  const sec = s.toFixed(1).padStart(4, "0");
  return h > 0 ? `${sign}${h}:${String(m).padStart(2, "0")}:${sec}` : `${sign}${m}:${sec}`;
}

export const ZOOM_HALF_WINDOW_S = 10;

/** The x-range for "zoom to +-10 s around t", kept inside [0, duration] without shrinking. */
export function zoomRange(
  t: number,
  duration: number,
  half: number = ZOOM_HALF_WINDOW_S,
): [number, number] {
  const width = Math.min(2 * half, Math.max(duration, 2 * half));
  let lo = t - half;
  let hi = t + half;
  if (lo < 0) {
    lo = 0;
    hi = width;
  }
  if (duration > width && hi > duration) {
    hi = duration;
    lo = duration - width;
  }
  return [lo, hi];
}

export const STATUS_COLOURS: Record<CheckStatus, { bg: string; fg: string }> = {
  ok: { bg: "#d1fae5", fg: "#065f46" },
  warn: { bg: "#fef3c7", fg: "#92400e" },
  fail: { bg: "#fee2e2", fg: "#991b1b" },
  unavailable: { bg: "#e5e7eb", fg: "#4b5563" },
};

export function statusColour(status: CheckStatus): { bg: string; fg: string } {
  return STATUS_COLOURS[status];
}

const WARN_LEVELS = new Set(["WARNING"]);
const ERROR_LEVELS = new Set(["ERROR", "CRITICAL", "ALERT", "EMERGENCY"]);

export function isWarning(level: string): boolean {
  return WARN_LEVELS.has(level.toUpperCase());
}

export function isError(level: string): boolean {
  return ERROR_LEVELS.has(level.toUpperCase());
}

export function countWarningsAndErrors(messages: LogMessage[]): { warnings: number; errors: number } {
  let warnings = 0;
  let errors = 0;
  for (const m of messages) {
    if (isWarning(m.level)) warnings++;
    else if (isError(m.level)) errors++;
  }
  return { warnings, errors };
}

/** Distinct levels in the order of severity, for the filter dropdown. */
const LEVEL_ORDER = ["EMERGENCY", "ALERT", "CRITICAL", "ERROR", "WARNING", "NOTICE", "INFO", "DEBUG"];

export function levelsPresent(messages: LogMessage[]): string[] {
  const present = new Set(messages.map((m) => m.level.toUpperCase()));
  const known = LEVEL_ORDER.filter((l) => present.has(l));
  const other = [...present].filter((l) => !LEVEL_ORDER.includes(l)).sort();
  return [...known, ...other];
}

export function filterByLevel(messages: LogMessage[], level: string): LogMessage[] {
  return level === "ALL" ? messages : messages.filter((m) => m.level.toUpperCase() === level);
}

/** Index of the sample in sorted `times` closest to `t`; -1 if empty. */
export function nearestIndex(times: number[], t: number): number {
  if (times.length === 0) return -1;
  let lo = 0;
  let hi = times.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (times[mid] < t) lo = mid + 1;
    else hi = mid;
  }
  if (lo > 0 && Math.abs(times[lo - 1] - t) <= Math.abs(times[lo] - t)) return lo - 1;
  return lo;
}

export type XRange = [number, number];

/** Reads the x-range out of a plotly_relayout event, if it carries one. */
export function parseRelayout(e: Record<string, unknown>): XRange | null | undefined {
  if (e["xaxis.autorange"] === true) return null;
  const lo = e["xaxis.range[0]"];
  const hi = e["xaxis.range[1]"];
  if (typeof lo === "number" && typeof hi === "number") return [lo, hi];
  const both = e["xaxis.range"];
  if (Array.isArray(both) && typeof both[0] === "number" && typeof both[1] === "number") {
    return [both[0], both[1]];
  }
  return undefined; // not an x-axis change
}

import { expect, it } from "vitest";
import {
  countWarningsAndErrors,
  filterByLevel,
  formatTime,
  levelsPresent,
  nearestIndex,
  statusColour,
  zoomRange,
} from "./lib";

const msg = (t_s: number, level: string) => ({ t_s, level, text: "x" });

it("formats times", () => {
  expect(formatTime(0)).toBe("0:00.0");
  expect(formatTime(75.4)).toBe("1:15.4");
  expect(formatTime(3725)).toBe("1:02:05.0");
  expect(formatTime(-0.5)).toBe("-0:00.5");
});

it("zooms to +-10 s around a time", () => {
  expect(zoomRange(50, 100)).toEqual([40, 60]);
});

it("keeps the zoom window inside the log without shrinking it", () => {
  expect(zoomRange(3, 100)).toEqual([0, 20]);
  expect(zoomRange(98, 100)).toEqual([80, 100]);
});

it("handles logs shorter than the window", () => {
  expect(zoomRange(2, 5)).toEqual([0, 20]);
});

it("maps every status to a colour pair", () => {
  for (const s of ["ok", "warn", "fail", "unavailable"] as const) {
    expect(statusColour(s).bg).toMatch(/^#/);
    expect(statusColour(s).fg).toMatch(/^#/);
  }
  expect(statusColour("ok")).not.toEqual(statusColour("fail"));
});

it("counts warnings and errors", () => {
  const ms = [msg(1, "INFO"), msg(2, "WARNING"), msg(3, "ERROR"), msg(4, "CRITICAL"), msg(5, "DEBUG")];
  expect(countWarningsAndErrors(ms)).toEqual({ warnings: 1, errors: 2 });
});

it("filters by level and lists levels by severity", () => {
  const ms = [msg(1, "INFO"), msg(2, "ERROR"), msg(3, "WARNING"), msg(4, "ERROR")];
  expect(filterByLevel(ms, "ALL")).toHaveLength(4);
  expect(filterByLevel(ms, "ERROR")).toHaveLength(2);
  expect(levelsPresent(ms)).toEqual(["ERROR", "WARNING", "INFO"]);
});

it("finds the nearest sample", () => {
  const t = [0, 1, 2, 10];
  expect(nearestIndex(t, -5)).toBe(0);
  expect(nearestIndex(t, 1.4)).toBe(1);
  expect(nearestIndex(t, 1.6)).toBe(2);
  expect(nearestIndex(t, 7)).toBe(3);
  expect(nearestIndex(t, 99)).toBe(3);
  expect(nearestIndex([], 1)).toBe(-1);
});

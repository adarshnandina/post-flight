import { expect, it } from "vitest";
import { parseRelayout } from "./lib";

it("reads a drag-zoom event", () => {
  expect(parseRelayout({ "xaxis.range[0]": 3, "xaxis.range[1]": 9 })).toEqual([3, 9]);
});

it("reads an array-form range event", () => {
  expect(parseRelayout({ "xaxis.range": [1, 2] })).toEqual([1, 2]);
});

it("maps a double-click reset to null", () => {
  expect(parseRelayout({ "xaxis.autorange": true })).toBeNull();
});

it("ignores events that are not about the x-axis", () => {
  expect(parseRelayout({ "yaxis.range[0]": 1 })).toBeUndefined();
});

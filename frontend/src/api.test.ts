import { afterEach, expect, it, vi } from "vitest";
import { ApiError, analyzeLog, loadSample } from "./api";

const file = new File(["x"], "a.ulg");

afterEach(() => vi.unstubAllGlobals());

it("returns the parsed analysis on success", async () => {
  const payload = { summary: { filename: "a.ulg" } };
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => payload }));
  expect(await analyzeLog(file, "http://x")).toEqual(payload);
});

it("shows the backend's 400 message", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: false,
      status: 400,
      json: async () => ({ detail: "Not a valid ULog file (bad header)." }),
    }),
  );
  await expect(analyzeLog(file, "http://x")).rejects.toThrow("Not a valid ULog file (bad header).");
});

it("falls back to a generic message when the error body is not JSON", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      json: async () => {
        throw new Error("not json");
      },
    }),
  );
  await expect(analyzeLog(file, "http://x")).rejects.toThrow("(500)");
});

it("explains when the backend is unreachable", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  const err = await analyzeLog(file, "http://x").catch((e: unknown) => e);
  expect(err).toBeInstanceOf(ApiError);
  expect((err as Error).message).toContain("Could not reach the backend");
});

it("loads the sample from a relative /api/sample path", async () => {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ ok: 1 }) });
  vi.stubGlobal("fetch", fetchMock);
  await loadSample();
  expect(fetchMock).toHaveBeenCalledWith("/api/sample", undefined);
});

it("explains an oversized upload rejected by the proxy in plain words", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: false,
      status: 413,
      json: async () => {
        throw new Error("not json");
      },
    }),
  );
  await expect(analyzeLog(file, "")).rejects.toThrow("too large");
});

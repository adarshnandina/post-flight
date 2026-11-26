import { afterEach, expect, it, vi } from "vitest";
import { getHealth } from "./api";

afterEach(() => vi.unstubAllGlobals());

it("returns the health payload", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "ok", version: "0.1.0" }) }),
  );
  expect(await getHealth("http://x")).toEqual({ status: "ok", version: "0.1.0" });
});

it("throws on a non-OK response", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 500 }));
  await expect(getHealth("http://x")).rejects.toThrow("500");
});

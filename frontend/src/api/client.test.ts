import { describe, expect, it, vi, beforeEach } from "vitest";
import { api, ApiError } from "./client";

const mockFetch = vi.fn();
vi.stubGlobal("fetch", mockFetch);

function jsonResponse(body: unknown, status = 200) {
  // return a NEW Response each call - bodies are single-use
  return () =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
    );
}

beforeEach(() => mockFetch.mockReset());

describe("api client", () => {
  it("fetches health", async () => {
    mockFetch.mockImplementation(jsonResponse({ status: "ok" }));
    const r = await api.health();
    expect(r.status).toBe("ok");
    expect(mockFetch).toHaveBeenCalledWith("/health", expect.anything());
  });

  it("encodes device_id in query params", async () => {
    mockFetch.mockImplementation(jsonResponse({ reading: null }));
    await api.latest("dev 1/x");
    const url = mockFetch.mock.calls[0][0] as string;
    expect(url).toContain("device_id=dev%201%2Fx");
  });

  it("throws ApiError with detail on non-2xx", async () => {
    mockFetch.mockImplementation(
      jsonResponse({ detail: "no readings stored yet" }, 404),
    );
    await expect(api.devices()).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
    });
    try {
      await api.devices();
    } catch (e) {
      expect(e).toBeInstanceOf(ApiError);
      expect((e as ApiError).message).toContain("no readings");
    }
  });

  it("returns forecast insufficient_data shape untouched", async () => {
    const payload = {
      status: "insufficient_data",
      model_used: null,
      horizon_hours: 24,
      points: [],
      metrics: null,
      required_hours: 336,
      available_hours: 3,
      notes: ["need more data"],
    };
    mockFetch.mockImplementation(jsonResponse(payload));
    const r = await api.mlForecast();
    expect(r.status).toBe("insufficient_data");
    expect(r.points).toHaveLength(0);
    expect(r.available_hours).toBe(3);
  });
});
